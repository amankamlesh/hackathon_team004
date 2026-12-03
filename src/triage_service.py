# Triage Service - Orchestrates signal extraction, multi-source retrieval, ranking, and synthesis

import os
import sys
from datetime import datetime
from typing import Dict, List, Optional

sys.path.insert(0, os.path.dirname(__file__))

from signal_extraction import extract_signals, detect_symptom_type  # noqa: E402
from retrieval import RetrievalEngine  # noqa: E402
from ranking import RankingEngine  # noqa: E402
from synthesis import SynthesisEngine  # noqa: E402


class TriageService:
    """Main orchestration service: the 3-stage triage pipeline."""

    def __init__(self, cases_data: Optional[List[Dict]] = None,
                 bugs_data: Optional[List[Dict]] = None,
                 playbooks_data: Optional[List[Dict]] = None,
                 open_cases_data: Optional[List[Dict]] = None):
        self.retrieval_engine = RetrievalEngine()
        self.ranking_engine = RankingEngine()
        self.synthesis_engine = SynthesisEngine()

        self.retrieval_engine.load_data(
            cases=cases_data,
            bugs=bugs_data,
            playbooks=playbooks_data,
            open_cases_data=open_cases_data,
        )

    @classmethod
    def from_data_dir(cls, data_dir: str) -> "TriageService":
        """Build a service loading the standard JSON files from a directory."""
        service = cls.__new__(cls)
        service.retrieval_engine = RetrievalEngine()
        service.ranking_engine = RankingEngine()
        service.synthesis_engine = SynthesisEngine()
        service.retrieval_engine.load_from_files(data_dir)
        return service

    # ------------------------------------------------------------------ #
    def triage_problem(self, problem_description: str, version: str = None,
                       component: str = None) -> Dict:
        """
        Full pipeline:
          STAGE 1: signal extraction
          STAGE 2: multi-source retrieval (keyword + version + component)
          STAGE 3: ranking + grounded synthesis
        """
        if not problem_description or not problem_description.strip():
            return {
                "signals": {},
                "precedent_cards": [],
                "retrieval_summary": {"total_candidates": 0},
                "active_cases": [],
                "concurrent_incident_alerts": [],
                "novel_issue": True,
                "timestamp": datetime.now().isoformat(),
                "error": "Empty problem statement",
            }

        # ---------- STAGE 1: SIGNAL EXTRACTION ----------
        signals = extract_signals(problem_description)
        if version:
            signals["product_version"] = version
        if component:
            signals["component"] = component

        symptom_type = detect_symptom_type(signals.get("symptoms", []))
        if symptom_type:
            signals["symptom_type"] = symptom_type

        # ---------- STAGE 2: MULTI-SOURCE RETRIEVAL ----------
        keywords = signals.get("match_keywords", [])
        retrieval_results = self.retrieval_engine.search_by_keywords(keywords)

        # Version-aware candidate expansion
        v = signals.get("product_version")
        if v:
            version_results = self.retrieval_engine.search_by_version(v)
            retrieval_results = self._merge(retrieval_results, version_results)

        # Component-aware candidate expansion
        c = signals.get("component")
        if c:
            component_results = self.retrieval_engine.search_by_component(c)
            retrieval_results = self._merge(retrieval_results, component_results)

        # ---------- STAGE 3: RANKING + SYNTHESIS ----------
        ranked = self.ranking_engine.rank_all(retrieval_results, signals)
        cards = self.synthesis_engine.generate_precedent_cards(ranked, signals)

        # ---------- CONCURRENT INCIDENT DETECTION ----------
        active_cases = self.retrieval_engine.get_active_cases()
        concurrent_alerts = self._detect_concurrent_incidents(ranked, signals, active_cases)

        # ---------- NOVEL-ISSUE GUARDRAIL ----------
        novel_issue = self._is_novel_issue(cards, ranked, signals)

        total_candidates = sum(
            len(ranked.get(k, [])) for k in
            ("ranked_cases", "ranked_bugs", "ranked_playbooks", "ranked_open_cases")
        )

        return {
            "signals": signals,
            "precedent_cards": cards,
            "retrieval_summary": {
                "total_candidates": total_candidates,
                "resolved_cases": len(ranked.get("ranked_cases", [])),
                "known_bugs": len(ranked.get("ranked_bugs", [])),
                "playbooks": len(ranked.get("ranked_playbooks", [])),
                "open_cases": len(ranked.get("ranked_open_cases", [])),
            },
            "active_cases": active_cases[:5],
            "concurrent_incident_alerts": concurrent_alerts,
            "novel_issue": novel_issue,
            "timestamp": datetime.now().isoformat(),
        }

    # ------------------------------------------------------------------ #
    def _merge(self, base: Dict[str, List[Dict]], extra: Dict[str, List[Dict]]) -> Dict:
        """Union of two retrieval result dicts, deduped by record id."""
        def rid(item: Dict) -> str:
            return str(item.get("case_id") or item.get("bug_id")
                       or item.get("playbook_id") or item.get("id") or id(item))

        merged: Dict[str, List[Dict]] = {}
        for source in ("cases", "bugs", "playbooks", "open_cases"):
            seen = set()
            combined = []
            for item in list(base.get(source, [])) + list(extra.get(source, [])):
                key = rid(item)
                if key not in seen:
                    seen.add(key)
                    combined.append(item)
            merged[source] = combined
        return merged

    def _detect_concurrent_incidents(self, ranked: Dict, signals: Dict,
                                     active_cases: List[Dict]) -> List[Dict]:
        """Flag open peer cases that strongly resemble the incoming ticket."""
        alerts = []
        ticket_v = signals.get("product_version")
        ticket_kws = {k.lower() for k in signals.get("match_keywords", [])}

        for case in active_cases:
            case_kws = {k.lower() for k in case.get("match_keywords", [])}
            case_text = str(case.get("symptoms", "")).lower()
            case_tokens = set(case_text.split())

            overlap = ticket_kws & (case_kws | case_tokens)
            # Require meaningful overlap: at least 3 shared technical signals
            # OR same version + at least 2 shared signals
            strong = len(overlap) >= 3 or (
                ticket_v and case.get("product_version") == ticket_v and len(overlap) >= 2
            )
            if strong:
                alerts.append({
                    "case_id": case.get("case_id", "UNKNOWN"),
                    "symptoms": case.get("symptoms", ""),
                    "version": case.get("product_version"),
                    "component": case.get("component"),
                    "opened": case.get("created_date"),
                    "shared_signals": sorted(overlap)[:6],
                    "severity": case.get("severity"),
                    "status": case.get("status"),
                })
        return alerts

    def _is_novel_issue(self, cards: List[Dict], ranked: Dict, signals: Dict) -> bool:
        """
        Novel-issue guardrail: no card is a strong, verified match.
        When True the UI must present diagnostic playbooks only — NOT a claimed root cause.
        """
        strong = [c for c in cards
                  if c["confidence"] >= 60
                  and c["verification_status"] in ("confirmed", "approved", "verified")]
        return len(strong) == 0


# ---------------------------------------------------------------------- #
_service_instance: Optional[TriageService] = None


def get_triage_service(data_dir: str = None) -> TriageService:
    """Lazy singleton bound to the repo's data directory."""
    global _service_instance
    if _service_instance is None:
        if data_dir is None:
            data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
        _service_instance = TriageService.from_data_dir(data_dir)
    return _service_instance


# ---------------------------------------------------------------------- #
# CLI demo harness
# ---------------------------------------------------------------------- #
if __name__ == "__main__":
    service = get_triage_service()

    scenarios = [
        ("Historical Case + Playbook Resolution",
         "Since upgrading our gateway nodes to v4.2 last night, nightly batch syncs "
         "stall at 80% with a timeout warning, even though CPU and memory look normal.",
         "v4.2", "gateway"),
        ("Active Incident & Concurrent Case Detection",
         "Intermittent sync failures with connection reset on our gateway nodes.",
         None, None),
        ("Version-Mismatch & Novel-Issue Guardrail",
         "Completely novel storage anomaly on v5.0 with strange memory leaks.",
         "v5.0", "storage"),
    ]

    for name, problem, v, comp in scenarios:
        print("=" * 72)
        print(f"SCENARIO: {name}")
        print("=" * 72)
        print(f"Ticket: {problem}\n")
        res = service.triage_problem(problem, version=v, component=comp)

        s = res["signals"]
        print(f"  Signals -> version={s.get('product_version')}, "
              f"component={s.get('component')}, symptom_type={s.get('symptom_type')}")
        print(f"  Candidates: {res['retrieval_summary']}")
        print(f"  Concurrent alerts: {len(res['concurrent_incident_alerts'])}")
        for a in res["concurrent_incident_alerts"]:
            print(f"    !! {a['case_id']} ({a['version']}, {a['severity']}): "
                  f"{str(a['symptoms'])[:60]}")
        print(f"  Novel-issue guardrail active: {res['novel_issue']}")
        print(f"  Precedent cards: {len(res['precedent_cards'])}")
        for card in res["precedent_cards"][:4]:
            print(f"\n   [{card['confidence']:>3}%] {card['title']}")
            print(f"          why: {card['why_matched'][:110]}")
            if card["key_differences"]:
                print(f"          guardrails: {card['key_differences'][0][:100]}")
            if card["next_steps"]:
                print(f"          next: {card['next_steps'][0][:80]}")
        print()
