# Synthesis Engine - Generates explainable precedent cards and action summaries
#
# IMPORTANT GROUNDING RULE: every card's claims are derived ONLY from fields
# present in the retrieved record. If a record lacks a field, the card says so
# explicitly rather than inventing content (anti-hallucination guardrail).

import re
from datetime import datetime
from typing import Dict, List, Any, Optional
from evidence import resolution_evidence, environment_differences
from local_search import concepts, record_text
from grounding import claims_for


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

        cards.sort(key=lambda c: (c["exact_id_match"], c["linked_id_match"], c['prioritized_peer'], c['exact_error_match'], c['detail_match'], c["confidence"], c["score_breakdown"].get("keywords", 0), c['hybrid_score'], c["rank_score"]), reverse=True)
        seen = set()
        cards = [c for c in cards if not (c["record_id"] in seen or seen.add(c["record_id"]))]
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
        confidence = self.match_confidence(item, signals, category)

        resolution_verified = resolution_evidence(item, category == 'ranked_playbooks')
        diagnostic = self._is_diagnostic(item, category)
        contradicted = self._contradicted_symptoms(item, signals)

        # ---------- why matched (grounded) ----------
        why = self._why_matched(item, signals, category)

        # ---------- key differences / guardrails ----------
        diffs = self._key_differences(item, signals, category)

        if diagnostic:
            diffs.append("Diagnostic guidance only — not a verified resolution for this ticket")
        if contradicted:
            diffs.append('SYMPTOM CONTRADICTION: ticket explicitly denies ' + ', '.join(contradicted))

        # ---------- next steps (grounded extraction) ----------
        steps = self._next_steps(item, category)

        # ---------- novelty detection (no real match) ----------
        is_novel = self._is_novel_match(rank_score, signals, item)

        # ---------- claims for grounding ----------
        claims = claims_for(item, record_id)

        # ---------- structured metadata for display ----------
        extended_metadata = self._extract_extended_metadata(item, category)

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
            "novelty_warning": is_novel or confidence < 60 or diagnostic,
            "diagnostic_only": diagnostic,
            "resolution_verified": resolution_verified and not diagnostic,
            "verification_label": 'Verified source resolution' if resolution_verified and not diagnostic else 'Diagnostic / resolution not verified',
            "exact_error_match": bool(item.get('_error_match')),
            "prioritized_peer": bool(item.get('_prioritize_peer')),
            "exact_id_match": bool(item.get('_exact_id_match')),
            "linked_id_match": bool(item.get('_linked_id_match')),
            "detail_match": bool(item.get('_detail_match')),
            "hybrid_score": item.get('_hybrid_score', 0),
            "claims": claims,
            "extended_metadata": extended_metadata,
        }

    # ------------------------------------------------------------------ #
    @staticmethod
    def _get_id(item: Dict) -> str:
        for key in ("case_id", "bug_id", "playbook_id", "id"):
            if item.get(key):
                return str(item[key])
        return "UNKNOWN"

    def match_confidence(self, item, signals, category):
        verification = (item.get('verification_status') or item.get('status') or 'unknown').lower()
        confidence = self._confidence(item.get('_rank_score', 0.0), verification, signals, item)
        if self._is_diagnostic(item, category) or category == 'ranked_open_cases':
            confidence = min(confidence, 55)
        if environment_differences(signals.get('environment'), item.get('environment', {})):
            confidence = min(confidence, 45)
        if self._contradicted_symptoms(item, signals):
            confidence = min(confidence, 30)
        return confidence

    @staticmethod
    def _is_diagnostic(item, category):
        return category == 'ranked_playbooks' and (not resolution_evidence(item, True)
                                                  or item.get('purpose') == 'diagnostic'
                                                  or 'diagnostic' in item.get('title', '').lower())

    @staticmethod
    def _contradicted_symptoms(item, signals):
        symptoms = str(item.get('symptoms', '')).lower()
        return [symptom for symptom in signals.get('absent_symptoms', []) if symptom in symptoms]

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
                                norm(item_v).split(".")[:2] != norm(ticket_v).split(".")[:2])

        if version_mismatch:
            base = min(base, 50)  # cap confidence on version-mismatched precedents (keep < 60 even with +5 verified bonus)

        # Unverified resolution guardrail
        if verification in ("confirmed", "approved", "verified"):
            base = min(100, base + 5)
        elif verification in ("draft",):
            base = min(base, 40)
        else:
            base = min(base, 55)

        # Novel-issue guardrail: very weak keyword overlap → low confidence.
        # A single generic token hit (e.g. just "storage") is not evidence of a
        # real precedent — require at least ~2 keyword hits (>= 5/25 sub-score)
        # before a card may claim moderate/high confidence.
        kbreakdown = item.get("_score_breakdown", {}).get("keywords", 0)
        if kbreakdown < 5:
            base = min(base, 35 if kbreakdown > 0 else 15)

        return max(0, min(100, base))

    def _why_matched(self, item: Dict, signals: Dict, category: str) -> str:
        """Grounded explanation built ONLY from fields present in the record."""
        reasons: List[str] = []
        if item.get('_error_match'):
            reasons.append('exact error signature overlap: ' + ', '.join(item['_error_match']))
        shared_concepts = concepts(signals.get('search_text', '')) & concepts(record_text(item))
        if shared_concepts:
            reasons.append('curated vocabulary bridge: ' + ', '.join(sorted(shared_concepts)) + ' (retrieval hint, not root-cause proof)')
        if item.get('_exact_id_match'):
            reasons.append('exact record ID lookup; confidence measures ticket relevance, not ID accuracy')
        elif item.get('_linked_id_match'):
            reasons.append('explicitly linked from the requested record')

        ticket_v = signals.get("product_version")
        ticket_c = signals.get("component")
        ticket_kws = [k.lower() for k in signals.get("match_keywords", [])]

        item_v = item.get("product_version")
        item_c = item.get("component")

        # Version evidence
        if ticket_v and item_v:
            if item_v.lower() == ticket_v.lower():
                reasons.append(f"exact version match on {item_v}")
            elif item_v.lower().split(".")[:2] == ticket_v.lower().split(".")[:2]:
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

        # Root cause category evidence
        rc_category = item.get("root_cause_category")
        if rc_category:
            reasons.append(f"root cause category: {rc_category}")

        # Title/summary evidence for playbooks
        if category == "ranked_playbooks":
            title = item.get("title")
            if title:
                reasons.append(f"playbook targets: \"{str(title)[:90]}\"")
            purpose = item.get("purpose")
            if purpose:
                reasons.append(f"playbook purpose: {purpose}")

        # Keyword overlap evidence — list which ticket signals hit this record
        matched = self._matched_keywords(item, ticket_kws)
        if matched:
            reasons.append(f"signal overlap on: {', '.join(matched[:5])}")

        # Owner/customer evidence
        if item.get("owner") and signals.get("owner"):
            if item.get("owner", "").lower() == signals.get("owner", "").lower():
                reasons.append(f"same owner: {item.get('owner')}")
        if item.get("customer") and signals.get("customer"):
            if item.get("customer", "").lower() == signals.get("customer", "").lower():
                reasons.append(f"same customer: {item.get('customer')}")

        # Severity evidence
        if item.get("severity") and signals.get("severity"):
            if item.get("severity", "").upper() == signals.get("severity", "").upper():
                reasons.append(f"matching severity: {item.get('severity')}")

        # Environment evidence
        ticket_environment = signals.get('environment')
        if ticket_environment and item.get('environment') == ticket_environment:
            reasons.append(f"same environment: {ticket_environment}")
        if item.get("deployment_type") and signals.get("deployment_type"):
            if item.get("deployment_type", "").lower() == signals.get("deployment_type", "").lower():
                reasons.append(f"same deployment: {item.get('deployment_type')}")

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
            fix_version = item.get("fix_version")
            if fix_version:
                reasons.append(f"fixed in version: {fix_version}")
            workaround = item.get("workaround")
            if workaround:
                reasons.append(f"has documented workaround")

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
                      "product_version", "owner", "customer", "environment",
                      "deployment_type", "impact", "root_cause_category",
                      "team", "tags", "purpose", "category"):
            val = item.get(field, "")
            if not val:
                continue
            text = " ".join(str(v) for v in val) if isinstance(val, list) else str(val)
            searchable.update(re.findall(r"\b[a-z][a-z0-9_]{2,}\b", text.lower()))
        return [kw for kw in ticket_kws if kw in searchable]

    def _key_differences(self, item: Dict, signals: Dict, category: str) -> List[str]:
        """Guardrail notes: version drift, unverified fixes, environment deltas."""
        diffs: List[str] = []
        diffs.extend(environment_differences(signals.get('environment'), item.get('environment', {})))

        ticket_v = signals.get("product_version")
        item_v = item.get("product_version")
        ticket_c = signals.get("component")
        item_c = item.get("component")

        if ticket_v and item_v and ticket_v.lower() != item_v.lower():
            if not (item_v.lower().split(".")[:2] == ticket_v.lower().split(".")[:2]):
                diffs.append(
                    f"VERSION MISMATCH: ticket is {ticket_v}, precedent is {item_v} — "
                    f"workaround may be obsolete or harmful on your version"
                )

        if ticket_c and item_c and ticket_c.lower() != item_c.lower():
            if not (ticket_c.lower() in item_c.lower() or item_c.lower() in ticket_c.lower()):
                diffs.append(f"component differs: ticket={ticket_c}, precedent={item_c}")

        # Owner difference
        if item.get("owner") and signals.get("owner"):
            if item.get("owner", "").lower() != signals.get("owner", "").lower():
                diffs.append(f"owner differs: ticket={signals.get('owner')}, precedent={item.get('owner')}")

        # Customer difference
        if item.get("customer") and signals.get("customer"):
            if item.get("customer", "").lower() != signals.get("customer", "").lower():
                diffs.append(f"customer differs: ticket={signals.get('customer')}, precedent={item.get('customer')}")

        # Deployment type difference
        if item.get("deployment_type") and signals.get("deployment_type"):
            if item.get("deployment_type", "").lower() != signals.get("deployment_type", "").lower():
                diffs.append(f"deployment differs: ticket={signals.get('deployment_type')}, precedent={item.get('deployment_type')}")

        verification = (item.get("verification_status") or item.get("status") or "").lower()
        if verification in ("draft",):
            diffs.append("UNVERIFIED: playbook is still in draft — validate before relying on it")
        elif verification in ("unknown",):
            diffs.append("verification status unknown — confirm resolution before applying")
        elif category == "ranked_cases" and verification not in ("confirmed", "approved", "verified"):
            diffs.append(f"resolution not confirmed (status: {verification}) — treat as unverified workaround")

        # Severity difference
        if item.get("severity") and signals.get("severity"):
            if item.get("severity", "").upper() != signals.get("severity", "").upper():
                diffs.append(f"severity differs: ticket={signals.get('severity')}, precedent={item.get('severity')}")

        # Symptom delta (helps TSR spot what's different)
        item_symptoms = item.get("symptoms")
        if item_symptoms and signals.get("symptoms"):
            first = item_symptoms if isinstance(item_symptoms, str) else (item_symptoms[0] if item_symptoms else "")
            diffs.append(f"precedent describes: {str(first)[:90]}")

        # Root cause category difference
        if item.get("root_cause_category") and signals.get("root_cause_category"):
            if item.get("root_cause_category", "").lower() != signals.get("root_cause_category", "").lower():
                diffs.append(f"root cause category differs: ticket={signals.get('root_cause_category')}, precedent={item.get('root_cause_category')}")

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
        return cleaned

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

    def _extract_extended_metadata(self, item: Dict, category: str) -> Dict[str, Any]:
        """Extract extended metadata fields for display in the UI."""
        metadata = {}

        # Common extended fields
        for field in ("owner", "team", "customer", "environment", "deployment_type",
                      "impact", "root_cause_category", "tags", "severity", "status",
                      "verification_status", "fix_version", "workaround", "regression_window"):
            if item.get(field):
                metadata[field] = item[field]

        # Playbook-specific fields
        if category == "ranked_playbooks":
            for field in ("purpose", "category", "prerequisites", "diagnostic_steps",
                          "verification_steps", "risk_level", "estimated_duration",
                          "escalation_path", "linked_bugs", "linked_playbooks"):
                if item.get(field):
                    metadata[field] = item[field]

        # Link fields
        for field in ("affected_cases", "applicable_cases", "related_cases"):
            if item.get(field):
                metadata[field] = item[field]

        return metadata
