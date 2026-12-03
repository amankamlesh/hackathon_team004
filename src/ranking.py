# Ranking Engine - Scores and ranks matches with relevance, version, and validity weights

import re
from taxonomy import normalize_component
from settings import load_settings
from datetime import datetime
from typing import Dict, List, Any, Tuple, Optional, Set


class RankingEngine:
    """Ranks retrieved matches by technical relevance, version compatibility, and resolution validity."""

    # Sub-score ranges (before weighting)
    VERSION_MAX = 30.0
    COMPONENT_MAX = 20.0
    KEYWORD_MAX = 25.0
    RECENCY_MAX = 10.0
    RESOLUTION_MAX = 10.0
    OWNER_MAX = 5.0
    CUSTOMER_MAX = 5.0
    TAG_MAX = 5.0
    SEVERITY_MAX = 5.0
    ENV_MAX = 5.0
    ROOT_CAUSE_MAX = 5.0
    PURPOSE_MAX = 5.0

    # Final weights (sum = 1.0)
    W_VERSION = 0.30
    W_COMPONENT = 0.15
    W_KEYWORD = 0.20
    W_RECENCY = 0.10
    W_RESOLUTION = 0.05
    W_OWNER = 0.05
    W_CUSTOMER = 0.03
    W_TAG = 0.03
    W_SEVERITY = 0.03
    W_ENV = 0.03
    W_ROOT_CAUSE = 0.02
    W_PURPOSE = 0.01

    def __init__(self, settings=None):
        self.settings = settings or load_settings()
        # Override weights from settings if present
        for name, weight in self.settings.get('weights', {}).items():
            setattr(self, 'W_' + name.upper(), weight)

    def rank_all(self, retrieval_results: Dict[str, List[Dict]], signals: Dict) -> Dict[str, List[Dict]]:
        """Rank every source's candidates. Returns dict of ranked, score-annotated lists."""
        ranked = {}
        source_to_ranked = {
            "cases": "ranked_cases",
            "bugs": "ranked_bugs",
            "playbooks": "ranked_playbooks",
            "open_cases": "ranked_open_cases",
        }
        for source, ranked_key in source_to_ranked.items():
            items = retrieval_results.get(source, [])
            ranked[ranked_key] = self._rank_items(items, signals, source)
        return ranked

    # ------------------------------------------------------------------ #
    def _rank_items(self, items: List[Dict], signals: Dict, source: str) -> List[Dict]:
        scored = []
        for item in items:
            score, breakdown = self._composite_score(item, signals, source)
            enriched = dict(item)  # shallow copy, don't mutate the store
            enriched["_rank_score"] = round(score, 2)
            enriched["_score_breakdown"] = breakdown
            scored.append((score, enriched))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [item for _, item in scored]

    def _composite_score(self, item: Dict, signals: Dict, source: str) -> Tuple[float, Dict]:
        v_score = self._version_score(item, signals.get("product_version"))
        c_score = self._component_score(item, signals.get("component"))
        k_score = self._keyword_score(item, signals.get("match_keywords", []))
        r_score = self._recency_score(item, source=source)
        q_score = self._resolution_score(item)
        o_score = self._owner_score(item, signals.get("owner"))
        cu_score = self._customer_score(item, signals.get("customer"))
        t_score = self._tag_score(item, signals.get("tags", []))
        s_score = self._severity_score(item, signals.get("severity"))
        e_score = self._environment_score(item, signals.get("environment"), signals.get("deployment_type"))
        rc_score = self._root_cause_score(item, signals.get("root_cause_category"))
        p_score = self._purpose_score(item, signals.get("purpose"), signals.get("category"))

        total = (
            v_score * self.W_VERSION +
            c_score * self.W_COMPONENT +
            k_score * self.W_KEYWORD +
            r_score * self.W_RECENCY +
            q_score * self.W_RESOLUTION +
            o_score * self.W_OWNER +
            cu_score * self.W_CUSTOMER +
            t_score * self.W_TAG +
            s_score * self.W_SEVERITY +
            e_score * self.W_ENV +
            rc_score * self.W_ROOT_CAUSE +
            p_score * self.W_PURPOSE
        )

        breakdown = {
            "version": round(v_score, 1),
            "component": round(c_score, 1),
            "keywords": round(k_score, 1),
            "recency": round(r_score, 1),
            "resolution": round(q_score, 1),
            "owner": round(o_score, 1),
            "customer": round(cu_score, 1),
            "tag": round(t_score, 1),
            "severity": round(s_score, 1),
            "environment": round(e_score, 1),
            "root_cause": round(rc_score, 1),
            "purpose": round(p_score, 1),
        }
        return total, breakdown

    # ------------------------------------------------------------------ #
    @staticmethod
    def _norm_version(v: str) -> str:
        """Normalize version strings: '4.2' -> 'v4.2', strip whitespace, lowercase."""
        v = (v or "").strip().lower()
        if v and not v.startswith("v"):
            v = "v" + v
        return v

    def _version_score(self, item: Dict, target: Optional[str]) -> float:
        """0-30. Exact = 30, same minor family = 20, adjacent major = 10, else 0."""
        item_v = self._norm_version(item.get("product_version") or "")
        if not target:
            return self.VERSION_MAX * 0.5  # unknown target: neutral

        if not item_v:
            return 0.0

        t = self._norm_version(target)
        if item_v == t:
            return self.VERSION_MAX

        # same minor family: v4.2 vs v4.2.1
        if item_v.startswith(t + ".") or t.startswith(item_v + "."):
            return self.VERSION_MAX * (20 / 30)

        # parse major.minor
        m_item = re.match(r"v?(\d+)\.(\d+)", item_v)
        m_targ = re.match(r"v?(\d+)\.(\d+)", t)
        if m_item and m_targ:
            maj_i, min_i = int(m_item.group(1)), int(m_item.group(2))
            maj_t, min_t = int(m_targ.group(1)), int(m_targ.group(2))
            if maj_i == maj_t and abs(min_i - min_t) == 1:
                return self.VERSION_MAX * (10 / 30)  # adjacent minor: weak relevance
        return 0.0

    def _component_score(self, item: Dict, target: Optional[str]) -> float:
        """0-20. Exact = 20, substring/related = 15, unknown target = 10, else 0."""
        item_c = normalize_component(item.get("component"))
        if not target:
            return self.COMPONENT_MAX * 0.5

        if not item_c:
            return 0.0

        t = normalize_component(target)
        if item_c == t:
            return self.COMPONENT_MAX
        if t in item_c or item_c in t:
            return self.COMPONENT_MAX * (15 / 20)

        # related-keyword overlap (e.g. "batch sync" vs "batch_worker")
        t_parts = set(t.replace("_", " ").split())
        i_parts = set(item_c.replace("_", " ").split())
        if t_parts & i_parts:
            return self.COMPONENT_MAX * (15 / 20)
        return 0.0

    def _keyword_score(self, item: Dict, keywords: List[str]) -> float:
        """0-25, proportional to fraction of the ticket's signals found in the item."""
        if not keywords:
            return self.KEYWORD_MAX * 0.5

        searchable: Set[str] = set()
        for kw in item.get("match_keywords", []) or []:
            searchable.add(str(kw).lower())
            searchable.update(str(kw).lower().split())

        # Include all searchable fields including new extended ones
        for field in ("symptoms", "error_signature", "error_signatures",
                      "root_cause", "summary", "title", "component",
                      "product_version", "owner", "customer", "environment",
                      "deployment_type", "impact", "root_cause_category",
                      "team", "tags", "purpose", "category"):
            val = item.get(field, "")
            if not val:
                continue
            if isinstance(val, list):
                text = " ".join(str(v) for v in val)
            else:
                text = str(val)
            searchable.update(t for t in _tokenize(text) if len(t) >= 3)

        for field in ("resolution_steps", "actions"):
            for step in item.get(field, []) or []:
                searchable.update(_tokenize(str(step)))

        hits = sum(1 for kw in keywords if kw.lower() in searchable)
        ratio = hits / len(keywords)
        return round(self.KEYWORD_MAX * ratio, 2)

    def _recency_score(self, item: Dict, today: Optional[datetime] = None, source='cases') -> float:
        """0-10. Linear decay over 730 days; unknown date = neutral 5."""
        created = item.get("created_date", "")
        if not created:
            return self.RECENCY_MAX * 0.5

        parsed = None
        if isinstance(created, datetime):
            parsed = created
        elif isinstance(created, str):
            for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d"):
                try:
                    parsed = datetime.strptime(created, fmt)
                    break
                except ValueError:
                    continue
        if parsed is None:
            return self.RECENCY_MAX * 0.5

        today = today or datetime.fromisoformat(self.settings['reference_date'])
        age_days = max(0, (today - parsed).days)
        decay = self.settings['decay_days'].get(source, 730)
        capped = min(age_days, decay)
        return round(self.RECENCY_MAX * (1 - capped / decay), 2)

    def _resolution_score(self, item: Dict, source: str = None) -> float:
        """0-15 by verification quality. Confirmed/approved > active > draft > unknown."""
        status = (item.get("verification_status") or item.get("status") or "unknown").lower()
        table = {
            "confirmed": 15.0, "approved": 15.0, "verified": 15.0,
            "fix_in_progress": 8.0, "active": 8.0, "open": 8.0,
            "in_progress": 8.0, "draft": 3.0,
        }
        return table.get(status, 1.0)

    def _owner_score(self, item: Dict, target: Optional[str]) -> float:
        """0-5. Exact owner match = 5, team overlap = 3, else 0."""
        if not target:
            return self.OWNER_MAX * 0.5

        item_owner = (item.get("owner") or "").strip().lower()
        item_team = (item.get("team") or "").strip().lower()
        t = target.strip().lower()

        if item_owner == t or item_team == t:
            return self.OWNER_MAX
        if t in item_owner or t in item_team or item_owner in t or item_team in t:
            return self.OWNER_MAX * (3 / 5)
        return 0.0

    def _customer_score(self, item: Dict, target: Optional[str]) -> float:
        """0-5. Exact customer match = 5, substring = 3, else 0."""
        if not target:
            return self.CUSTOMER_MAX * 0.5

        item_customer = (item.get("customer") or "").strip().lower()
        t = target.strip().lower()

        if item_customer == t:
            return self.CUSTOMER_MAX
        if t in item_customer or item_customer in t:
            return self.CUSTOMER_MAX * (3 / 5)
        return 0.0

    def _tag_score(self, item: Dict, target_tags: List[str]) -> float:
        """0-5. Fraction of target tags present in item's tags."""
        if not target_tags:
            return self.TAG_MAX * 0.5

        item_tags = set(t.lower() for t in (item.get("tags") or []))
        if not item_tags:
            return 0.0

        target_set = set(t.lower() for t in target_tags)
        hits = len(item_tags & target_set)
        ratio = hits / len(target_set)
        return round(self.TAG_MAX * ratio, 2)

    def _severity_score(self, item: Dict, target: Optional[str]) -> float:
        """0-5. Matching severity = 5, adjacent = 3, else 0."""
        if not target:
            return self.SEVERITY_MAX * 0.5

        item_sev = (item.get("severity") or "").strip().upper()
        t = target.strip().upper()

        severity_order = {"S1": 4, "S2": 3, "S3": 2, "S4": 1}

        if item_sev == t:
            return self.SEVERITY_MAX

        if item_sev in severity_order and t in severity_order:
            diff = abs(severity_order[item_sev] - severity_order[t])
            if diff == 1:
                return self.SEVERITY_MAX * (3 / 5)
        return 0.0

    def _environment_score(self, item: Dict, target_env: Optional[str], target_deployment: Optional[str]) -> float:
        """0-5. Match environment and/or deployment_type."""
        score = 0.0
        max_score = 0.0

        if target_env:
            max_score += 2.5
            item_env = (item.get("environment") or "").strip().lower()
            if item_env == target_env.strip().lower():
                score += 2.5
            elif target_env.strip().lower() in item_env:
                score += 1.5

        if target_deployment:
            max_score += 2.5
            item_deploy = (item.get("deployment_type") or "").strip().lower()
            if item_deploy == target_deployment.strip().lower():
                score += 2.5
            elif target_deployment.strip().lower() in item_deploy:
                score += 1.5

        if max_score == 0:
            return self.ENV_MAX * 0.5
        return round(score * (self.ENV_MAX / max_score), 2)

    def _root_cause_score(self, item: Dict, target: Optional[str]) -> float:
        """0-5. Exact root_cause_category match = 5."""
        if not target:
            return self.ROOT_CAUSE_MAX * 0.5

        item_rc = (item.get("root_cause_category") or "").strip().lower()
        t = target.strip().lower()

        if item_rc == t:
            return self.ROOT_CAUSE_MAX
        if t in item_rc or item_rc in t:
            return self.ROOT_CAUSE_MAX * (3 / 5)
        return 0.0

    def _purpose_score(self, item: Dict, target_purpose: Optional[str], target_category: Optional[str]) -> float:
        """0-5. Match playbook purpose and/or category (for playbooks)."""
        if not target_purpose and not target_category:
            return self.PURPOSE_MAX * 0.5

        score = 0.0
        max_score = 0.0

        if target_purpose:
            max_score += 2.5
            item_purpose = (item.get("purpose") or "").strip().lower()
            if item_purpose == target_purpose.strip().lower():
                score += 2.5

        if target_category:
            max_score += 2.5
            item_category = (item.get("category") or "").strip().lower()
            if item_category == target_category.strip().lower():
                score += 2.5

        if max_score == 0:
            return self.PURPOSE_MAX * 0.5
        return round(score * (self.PURPOSE_MAX / max_score), 2)

    # Kept for API compatibility with the original design
    def _calculate_resolution_score(self, item: Dict, item_type: str) -> float:
        return self._resolution_score(item)


def _tokenize(text: str) -> Set[str]:
    return set(re.findall(r"\b[a-z][a-z0-9_]{2,}\b", text.lower()))