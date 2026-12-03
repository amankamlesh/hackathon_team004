# Ranking Engine - Scores and ranks matches with relevance, version, and validity weights

import re
from datetime import datetime
from typing import Dict, List, Any, Tuple, Optional, Set


class RankingEngine:
    """Ranks retrieved matches by technical relevance, version compatibility, and resolution validity."""

    # Sub-score ranges (before weighting)
    VERSION_MAX = 30.0
    COMPONENT_MAX = 20.0
    KEYWORD_MAX = 25.0
    RECENCY_MAX = 10.0
    RESOLUTION_MAX = 15.0

    # Final weights (sum = 1.0)
    W_VERSION = 0.35
    W_COMPONENT = 0.20
    W_KEYWORD = 0.25
    W_RECENCY = 0.15
    W_RESOLUTION = 0.05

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
        r_score = self._recency_score(item)
        q_score = self._resolution_score(item)

        total = (
            v_score * self.W_VERSION +
            c_score * self.W_COMPONENT +
            k_score * self.W_KEYWORD +
            r_score * self.W_RECENCY +
            q_score * self.W_RESOLUTION
        )

        breakdown = {
            "version": round(v_score, 1),
            "component": round(c_score, 1),
            "keywords": round(k_score, 1),
            "recency": round(r_score, 1),
            "resolution": round(q_score, 1),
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
        item_c = (item.get("component") or "").strip().lower()
        if not target:
            return self.COMPONENT_MAX * 0.5

        if not item_c:
            return 0.0

        t = target.strip().lower()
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

        for field in ("symptoms", "error_signature", "error_signatures",
                      "root_cause", "summary", "title", "component",
                      "product_version"):
            val = item.get(field, "")
            if not val:
                continue
            text = " ".join(str(v) for v in val) if isinstance(val, list) else str(val)
            searchable.update(t for t in _tokenize(text) if len(t) >= 3)

        for field in ("resolution_steps", "actions"):
            for step in item.get(field, []) or []:
                searchable.update(_tokenize(str(step)))

        hits = sum(1 for kw in keywords if kw.lower() in searchable)
        ratio = hits / len(keywords)
        return round(self.KEYWORD_MAX * ratio, 2)

    def _recency_score(self, item: Dict, today: Optional[datetime] = None) -> float:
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

        today = today or datetime(2026, 12, 3)
        age_days = max(0, (today - parsed).days)
        capped = min(age_days, 730)
        return round(self.RECENCY_MAX * (1 - capped / 730), 2)

    def _resolution_score(self, item: Dict, source: str = None) -> float:
        """0-15 by verification quality. Confirmed/approved > active > draft > unknown."""
        status = (item.get("verification_status") or item.get("status") or "unknown").lower()
        table = {
            "confirmed": 15.0, "approved": 15.0, "verified": 15.0,
            "fix_in_progress": 8.0, "active": 8.0, "open": 8.0,
            "in_progress": 8.0, "draft": 3.0,
        }
        return table.get(status, 1.0)

    # Kept for API compatibility with the original design
    def _calculate_resolution_score(self, item: Dict, item_type: str) -> float:
        return self._resolution_score(item)


def _tokenize(text: str) -> Set[str]:
    return set(re.findall(r"\b[a-z][a-z0-9_]{2,}\b", text.lower()))
