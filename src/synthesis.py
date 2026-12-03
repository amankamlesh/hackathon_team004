# Synthesis Engine - Generates explainable precedent cards and action summaries
#
# IMPORTANT GROUNDING RULE: every card's claims are derived ONLY from fields
# present in the retrieved record. If a record lacks a field, the card says so
# explicitly rather than inventing content (anti-hallucination guardrail).

import re
from datetime import datetime
from typing import Dict, List, Any, Optional


class SynthesisEngine:
    """Generates concise, grounded explanations and step-by-step action summaries."""

    # Rank-score thresholds for confidence bucketing
    HIGH_SCORE = 65.0
    MEDIUM_SCORE = 40.0

    def generate_precedent_cards(self, ranked_results: Dict, signals: Dict,
                                 max_cards: int = 12) -> List[Dict]:
        """Generate ranked precedent cards with explanations and next steps."""
        cards: List[Dict] = []

        category_labels = {
            "ranked_cases": ("Resolved Case", "case"),
            "ranked_bugs": ("Known Bug", "bug"),
            "ranked_playbooks": ("Playbook", "playbook"),
            "ranked_open_cases": ("Active Case", "case"),
        }

        for category, (label, type_name) in category_labels.items():
            for item in ranked_results.get(category, []):
                card = self._create_card(item, category, label, type_name, signals)
                if card["confidence"] > 0:
                    cards.append(card)

        cards.sort(key=lambda c: c["confidence"], reverse=True)
        return cards[:max_cards]

    # ------------------------------------------------------------------ #
    def _create_card(self, item: Dict, category: str, label: str,
                     type_name: str, signals: Dict) -> Dict:
        record_id = self._get_id(item)
        record_version = item.get("product_version")
        ticket_version = signals.get("product_version")
        verification = (item.get("verification_status")
                        or item.get("status") or "unknown").lower()

        # ---------- confidence ----------
        rank_score = item.get("_rank_score", 0.0)
        confidence = self._confidence(rank_score, verification, signals, item)

        # ---------- why matched (grounded) ----------
        why = self._why_matched(item, signals, category)

        # ---------- key differences / guardrails ----------
        diffs = self._key_differences(item, signals, category)

        # ---------- next steps (grounded extraction) ----------
        steps = self._next_steps(item, category)

        # ---------- novelty detection (no real match) ----------
        is_novel = self._is_novel_match(rank_score, signals, item)

        return {
            "title": f"{label} — {record_id}",
            "record_id": record_id,
            "item_type": type_name,
            "category_label": label,
            "confidence": confidence,
            "rank_score": rank_score,
            "score_breakdown": item.get("_score_breakdown", {}),
            "why_matched": why,
            "key_differences": diffs,
            "next_steps": steps,
            "source_citation": self._citation(item, type_name),
            "verification_status": verification,
            "product_version": record_version,
            "component": item.get("component"),
            "created_date": item.get("created_date"),
            "novelty_warning": is_novel,
        }

    # ------------------------------------------------------------------ #
    @staticmethod
    def _get_id(item: Dict) -> str:
        for key in ("case_id", "bug_id", "playbook_id", "id"):
            if item.get(key):
                return str(item[key])
        return "UNKNOWN"

    def _confidence(self, rank_score: float, verification: str,
                    signals: Dict, item: Dict) -> int:
        """0-100 integer. Includes guardrail dampening for version drift & unverified fixes."""
        # Base from rank score (0-100 mapped from ~0-25 realistic band)
        base = min(100, int(round(rank_score * 4)))

        # Version drift guardrail (normalize '4.2' vs 'v4.2')
        ticket_v = signals.get("product_version")
        item_v = item.get("product_version")
        norm = lambda s: (s or "").strip().lower() if not s or s.strip().lower().startswith("v") \
            else "v" + s.strip().lower()
        version_mismatch = bool(ticket_v and item_v and
                                norm(ticket_v) != norm(item_v) and
                                not norm(item_v).startswith(norm(ticket_v)))

        if version_mismatch:
            base = min(base, 50)  # cap confidence on version-mismatched precedents (keep < 60 even with +5 verified bonus)

        # Unverified resolution guardrail
        if verification in ("confirmed", "approved", "verified"):
            base = min(100, base + 5)
        elif verification in ("draft",):
            base = min(base, 40)

        # Novel-issue guardrail: very weak keyword overlap → low confidence.
        # A single generic token hit (e.g. just "storage") is not evidence of a
        # real precedent — require at least ~2 keyword hits (>= 5/25 sub-score)
        # before a card may claim moderate/high confidence.
        kbreakdown = item.get("_score_breakdown", {}).get("keywords", 0)
        if kbreakdown < 5:
            base = min(base, 35)

        return max(0, min(100, base))

    def _why_matched(self, item: Dict, signals: Dict, category: str) -> str:
        """Grounded explanation built ONLY from fields present in the record."""
        reasons: List[str] = []

        ticket_v = signals.get("product_version")
        ticket_c = signals.get("component")
        ticket_kws = [k.lower() for k in signals.get("match_keywords", [])]

        item_v = item.get("product_version")
        item_c = item.get("component")

        # Version evidence
        if ticket_v and item_v:
            if item_v.lower() == ticket_v.lower():
                reasons.append(f"exact version match on {item_v}")
            elif item_v.lower().startswith(ticket_v.lower()) or ticket_v.lower().startswith(item_v.lower()):
                reasons.append(f"same version family ({item_v} vs {ticket_v})")
            else:
                reasons.append(f"version differs (precedent: {item_v}, ticket: {ticket_v}) — verify applicability")

        # Component evidence
        if ticket_c and item_c:
            if item_c.lower() == ticket_c.lower():
                reasons.append(f"same component: {item_c}")
            elif ticket_c.lower() in item_c.lower() or item_c.lower() in ticket_c.lower():
                reasons.append(f"related component: {item_c}")

        # Symptom evidence — quote the record's own text
        item_symptoms = item.get("symptoms")
        if item_symptoms:
            text = item_symptoms if isinstance(item_symptoms, str) else "; ".join(item_symptoms)
            reasons.append(f"record symptom: \"{text[:100]}\"")

        # Root cause evidence
        root_cause = item.get("root_cause")
        if root_cause and category in ("ranked_bugs", "ranked_cases"):
            reasons.append(f"documented root cause: \"{str(root_cause)[:90]}\"")

        # Title/summary evidence for playbooks
        if category == "ranked_playbooks":
            title = item.get("title")
            if title:
                reasons.append(f"playbook targets: \"{str(title)[:90]}\"")

        # Keyword overlap evidence — list which ticket signals hit this record
        matched = self._matched_keywords(item, ticket_kws)
        if matched:
            reasons.append(f"signal overlap on: {', '.join(matched[:5])}")

        # Category-specific grounded facts
        if category == "ranked_open_cases":
            reasons.append(f"OPEN case from {self._age_text(item)} — concurrent incident suspected")
        elif category == "ranked_bugs":
            status = item.get("status", "")
            if status:
                reasons.append(f"bug status: {status}")
            affected = item.get("affected_cases") or []
            if affected:
                reasons.append(f"linked to {len(affected)} case(s): {', '.join(map(str, affected[:3]))}")

        return "; ".join(reasons) if reasons else "weak lexical overlap only — low confidence"

    def _matched_keywords(self, item: Dict, ticket_kws: List[str]) -> List[str]:
        """Which of the ticket's keywords appear in this record?"""
        if not ticket_kws:
            return []
        searchable: set = set()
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
            searchable.update(re.findall(r"\b[a-z][a-z0-9_]{2,}\b", text.lower()))
        return [kw for kw in ticket_kws if kw in searchable]

    def _key_differences(self, item: Dict, signals: Dict, category: str) -> List[str]:
        """Guardrail notes: version drift, unverified fixes, environment deltas."""
        diffs: List[str] = []

        ticket_v = signals.get("product_version")
        item_v = item.get("product_version")
        ticket_c = signals.get("component")
        item_c = item.get("component")

        if ticket_v and item_v and ticket_v.lower() != item_v.lower():
            if not (item_v.lower().startswith(ticket_v.lower()) or
                    ticket_v.lower().startswith(item_v.lower())):
                diffs.append(
                    f"VERSION MISMATCH: ticket is {ticket_v}, precedent is {item_v} — "
                    f"workaround may be obsolete or harmful on your version"
                )

        if ticket_c and item_c and ticket_c.lower() != item_c.lower():
            if not (ticket_c.lower() in item_c.lower() or item_c.lower() in ticket_c.lower()):
                diffs.append(f"component differs: ticket={ticket_c}, precedent={item_c}")

        verification = (item.get("verification_status") or item.get("status") or "").lower()
        if verification in ("draft",):
            diffs.append("UNVERIFIED: playbook is still in draft — validate before relying on it")
        elif verification in ("unknown",):
            diffs.append("verification status unknown — confirm resolution before applying")
        elif category == "ranked_cases" and verification not in ("confirmed", "approved", "verified"):
            diffs.append(f"resolution not confirmed (status: {verification}) — treat as unverified workaround")

        # Symptom delta (helps TSR spot what's different)
        item_symptoms = item.get("symptoms")
        if item_symptoms and signals.get("symptoms"):
            first = item_symptoms if isinstance(item_symptoms, str) else (item_symptoms[0] if item_symptoms else "")
            diffs.append(f"precedent describes: {str(first)[:90]}")

        return diffs

    def _next_steps(self, item: Dict, category: str) -> List[str]:
        """Extract actions STRICTLY from the record's own step fields — never invent."""
        if category == "ranked_playbooks":
            steps = item.get("actions") or []
        elif category in ("ranked_cases", "ranked_open_cases"):
            steps = item.get("resolution_steps") or []
        elif category == "ranked_bugs":
            steps = item.get("resolution_steps") or []
        else:
            steps = []

        cleaned = [str(s).strip() for s in steps if str(s).strip()]
        return cleaned[:6]

    def _is_novel_match(self, rank_score: float, signals: Dict, item: Dict) -> bool:
        """True when the match is weak enough that it should NOT be presented as a fix."""
        breakdown = item.get("_score_breakdown", {})
        keyword_score = breakdown.get("keywords", 0.0)
        version_score = breakdown.get("version", 0.0)
        return keyword_score < 5 and version_score < 20 and rank_score < 25

    def _citation(self, item: Dict, type_name: str) -> Dict[str, str]:
        return {
            "id": self._get_id(item),
            "type": type_name,
            "version": item.get("product_version") or "N/A",
            "status": item.get("verification_status") or item.get("status") or "unknown",
            "date": item.get("created_date") or "N/A",
        }

    def _age_text(self, item: Dict) -> str:
        created = item.get("created_date", "")
        if not created:
            return "unknown date"
        parsed = None
        if isinstance(created, str):
            for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d"):
                try:
                    parsed = datetime.strptime(created, fmt)
                    break
                except ValueError:
                    continue
        if parsed is None:
            return created
        today = datetime(2026, 12, 3)
        days = max(0, (today - parsed).days)
        if days == 0:
            return "today"
        if days < 7:
            return f"{days}d ago"
        if days < 30:
            return f"{days // 7}w ago"
        if days < 365:
            return f"{days // 30}mo ago"
        return f"{days // 365}y ago"
