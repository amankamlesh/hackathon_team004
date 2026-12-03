# Triage Service - Orchestrates signal extraction, multi-source retrieval, ranking, and synthesis

import os
import sys
import re
from datetime import datetime
from typing import Dict, List, Optional

sys.path.insert(0, os.path.dirname(__file__))

from signal_extraction import extract_signals, detect_symptom_type  # noqa: E402
from retrieval import RetrievalEngine  # noqa: E402
from ranking import RankingEngine  # noqa: E402
from synthesis import SynthesisEngine  # noqa: E402
from local_search import LocalIndex, concepts, record_text, tokens
from grounding import claims_for, validate_claims
from insights import assess
from evidence import version_family, environment_differences
from taxonomy import normalize_component


CATALOG_QUERY = re.compile(
    r'(?:(?:show|list|display|give|get|export|find|i want)\s+(?:me\s+)?(?:the\s+)?)?'
    r'(?:all\s+(?:the\s+)?|every\s+)?(?:available\s+)?'
    r'(cases?|bugs?|playbooks?|records?|data)(?:\s+(?:data|records|details))?'
    r'(?:\s+please)?[?.!]*', re.I,
)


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
        self.local_index = None

    @classmethod
    def from_data_dir(cls, data_dir: str) -> "TriageService":
        """Build a service loading the standard JSON files from a directory."""
        service = cls()
        service.retrieval_engine.load_from_files(data_dir)
        return service

    # ------------------------------------------------------------------ #
    def triage_problem(self, problem_description: str, version: str = None,
                       component: str = None, signal_overrides=None, **filters) -> Dict:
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
        if signal_overrides:
            from validation import validate_signal_overrides
            validate_signal_overrides(signal_overrides)
            signals.update(signal_overrides)
        if version:
            signals["product_version"] = self.ranking_engine._norm_version(version)
        if component:
            signals["component"] = component

        catalog = CATALOG_QUERY.fullmatch(problem_description.strip())
        if catalog:
            source = catalog[1].lower().rstrip('s')
            sources = {'case': {'cases', 'open_cases'}, 'bug': {'bugs'}, 'playbook': {'playbooks'}}
            groups = {
                name: items for name, items in self.retrieval_engine.get_all_results().items()
                if name in sources.get(source, self.retrieval_engine.SOURCES)
            }
            if version:
                filters['product_version'] = self.ranking_engine._norm_version(version)
            if component:
                filters['component'] = normalize_component(component)
            groups = self._apply_filters(groups, filters)
            hits = self._search_hits(groups)
            return {
                'query': problem_description,
                'input_context': {'version': version, 'component': component, 'signal_overrides': signal_overrides},
                'mode': 'catalog', 'signals': signals, 'record_matches': [],
                'precedent_cards': [], 'search_hits': hits,
                'retrieval_summary': {'total_candidates': len(hits), 'resolved_cases': len(groups.get('cases', [])),
                                      'known_bugs': len(groups.get('bugs', [])), 'playbooks': len(groups.get('playbooks', [])),
                                      'open_cases': len(groups.get('open_cases', []))},
                'active_cases': [], 'concurrent_incident_alerts': [], 'novel_issue': False,
                'timestamp': datetime.now().isoformat(),
            }

        symptom_type = detect_symptom_type(signals.get("symptoms", []))
        if symptom_type:
            signals["symptom_type"] = symptom_type

        # ---------- STAGE 2: MULTI-SOURCE RETRIEVAL ----------
        keywords = signals.get("match_keywords", [])
        record_matches = self.retrieval_engine.search_records(problem_description)
        exact_results = self.retrieval_engine.search_by_record_id(problem_description)
        id_only = bool(re.search(r'\b(?:CASE|BUG|PB)-[\w.-]+', problem_description, re.I)) and not signals.get('symptoms')
        # Short ID requests are lookup operations; long ticket descriptions still use triage.
        id_only = id_only and len(tokens(problem_description)) <= 8 and not version and not component
        retrieval_results = self._merge(
            exact_results,
            self.retrieval_engine.search_by_keywords(keywords, top_n=None),
        )
        lookup_results = {source: [] for source in self.retrieval_engine.SOURCES}
        for match in record_matches:
            lookup_results[match['source']].append(dict(match['record'], _detail_match=True))
        retrieval_results = self._merge(retrieval_results, lookup_results)
        if id_only:
            retrieval_results = self._merge(exact_results, lookup_results)
        else:
            if self.local_index is None:
                self.local_index = LocalIndex(self.retrieval_engine.get_all_results())
            retrieval_results = self._merge(retrieval_results, self.local_index.search(
                signals.get('search_text', problem_description), limit=None))

        # Version-aware candidate expansion
        v = signals.get("product_version")
        if v and not id_only:
            version_results = self.retrieval_engine.search_by_version(v)
            retrieval_results = self._merge(retrieval_results, version_results)

        # Component-aware candidate expansion
        c = signals.get("component")
        if c and not id_only:
            component_results = self.retrieval_engine.search_by_component(c)
            retrieval_results = self._merge(retrieval_results, component_results)

        # ---------- STAGE 3: RANKING + SYNTHESIS ----------
        errors = {code.upper() for code in signals.get('error_signatures', [])}
        for items in self.retrieval_engine.get_all_results().values():
            for item in items:
                text = str(item.get('error_signature', '')) + ' ' + ' '.join(item.get('error_signatures', []))
                matched = errors & set(extract_signals(text)['error_signatures'])
                if matched:
                    source = next(s for s, group in self.retrieval_engine.get_all_results().items() if item in group)
                    retrieval_results = self._merge({s: [dict(item, _error_match=sorted(matched))] if s == source else [] for s in self.retrieval_engine.SOURCES}, retrieval_results)
        if filters and not id_only:
            retrieval_results = self._apply_filters(retrieval_results, filters)
        ranked = self.ranking_engine.rank_all(retrieval_results, signals)
        active_cases = self.retrieval_engine.get_active_cases()
        concurrent_alerts = self._detect_concurrent_incidents(ranked, signals, active_cases)
        alerted_ids = {alert['case_id'] for alert in concurrent_alerts}
        # Surface the highest-ranked peer before truncating the cards, without changing its score.
        if not id_only:
            peer = next((item for item in ranked['ranked_open_cases'] if item['case_id'] in alerted_ids), None)
            if peer:
                peer['_prioritize_peer'] = True
        cards = self.synthesis_engine.generate_precedent_cards(ranked, signals)
        records = {self.synthesis_engine._get_id(item): item for items in self.retrieval_engine.get_all_results().values() for item in items}
        for card in cards:
            record = records[card['record_id']]
            card['source_record'] = record
            card['match_label'] = 'Exact ID match' if card['exact_id_match'] else 'Linked record' if card['linked_id_match'] else 'Related record' if id_only else f"Relevance {card['confidence']}/100"
            card['claims'] = claims_for(record, card['record_id'])
            card['grounded'] = validate_claims(card['claims'], records)
            if not card['grounded']:
                card['claims'] = []
                card['next_steps'] = []
            card['comparison'] = [
                {'field': field, 'ticket': signals.get(field) or 'Not specified', 'record': record.get(field) or 'Not specified'}
                for field in ('product_version', 'component', 'symptoms', 'error_signatures', 'environment', 'resource_state')]

        # ---------- CONCURRENT INCIDENT DETECTION ----------
        for card in cards:
            card['concurrent_match'] = card['record_id'] in alerted_ids
        # ---------- NOVEL-ISSUE GUARDRAIL ----------
        novel_issue = self._is_novel_issue(cards, ranked, signals)

        total_candidates = sum(
            len(ranked.get(k, [])) for k in
            ("ranked_cases", "ranked_bugs", "ranked_playbooks", "ranked_open_cases")
        )

        return {
            "query": problem_description,
            "input_context": {"version": version, "component": component, "signal_overrides": signal_overrides},
            "mode": "lookup" if id_only else "triage",
            "signals": signals,
            "record_matches": record_matches,
            "precedent_cards": cards,
            "search_hits": self._search_hits(
                {source: ranked[f'ranked_{source}'] for source in self.retrieval_engine.SOURCES},
                signals=None if id_only else signals,
            ),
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
            "insights": assess(problem_description, signals, active_cases, self.ranking_engine.settings),
            "timestamp": datetime.now().isoformat(),
        }

    # ------------------------------------------------------------------ #
    def _search_hits(self, groups, signals=None):
        hits = [
            {
                'record_id': self.synthesis_engine._get_id(record),
                'source': 'cases' if source == 'open_cases' else source,
                'title': record.get('title') or '',
                'status': record.get('status') or '',
                **({'confidence': self.synthesis_engine.match_confidence(record, signals, f'ranked_{source}')}
                   if signals is not None else {}),
                **(self._match_details(record, signals) if signals is not None else {}),
            }
            for source, records in groups.items() for record in records
        ]
        if signals is not None:
            hits.sort(key=lambda hit: hit['confidence'], reverse=True)
        return hits

    def _match_details(self, record, signals):
        """Explain the evidence used for retrieval without inferring a root cause."""
        reasons = []
        if record.get('_error_match'):
            reasons.append('Exact error signatures: ' + ', '.join(record['_error_match']))
        keywords = self.synthesis_engine._matched_keywords(record, signals.get('match_keywords', []))
        if keywords:
            reasons.append('Shared search terms: ' + ', '.join(keywords[:8]))
        shared_concepts = concepts(signals.get('search_text', '')) & concepts(record_text(record))
        if shared_concepts:
            reasons.append('Shared technical topics: ' + ', '.join(topic.replace('_', ' ') for topic in sorted(shared_concepts)))
        ticket_version, record_version = signals.get('product_version'), record.get('product_version')
        if ticket_version and record_version:
            normalize = self.ranking_engine._norm_version
            if normalize(ticket_version) == normalize(record_version):
                reasons.append(f'Same product version: {record_version}')
            elif version_family(ticket_version) and version_family(ticket_version) == version_family(record_version):
                reasons.append(f'Same version family: ticket {ticket_version}, record {record_version}')
            else:
                reasons.append(f'Version differs: ticket {ticket_version}, record {record_version}')
        ticket_component = normalize_component(signals.get('component'))
        if ticket_component and ticket_component == normalize_component(record.get('component')):
            reasons.append(f'Same component: {record["component"]}')
        if record.get('_detail_match'):
            reasons.append('The search terms occur in the record.')
        if not reasons:
            reasons.append('Limited evidence from related terms or metadata.')
        return {
            'symptoms': record.get('symptoms') or '',
            'why_matched': reasons,
        }

    def _merge(self, base: Dict[str, List[Dict]], extra: Dict[str, List[Dict]]) -> Dict:
        """Union of two retrieval result dicts, deduped by record id."""
        def rid(item: Dict) -> str:
            return str(item.get("case_id") or item.get("bug_id")
                       or item.get("playbook_id") or item.get("id") or id(item))

        merged: Dict[str, List[Dict]] = {}
        for source in ("cases", "bugs", "playbooks", "open_cases"):
            seen = {}
            combined = []
            for item in list(base.get(source, [])) + list(extra.get(source, [])):
                key = rid(item)
                if key not in seen:
                    copied = dict(item)
                    seen[key] = copied
                    combined.append(copied)
                else:
                    for marker in ('_exact_id_match', '_linked_id_match', '_detail_match', '_hybrid_score', '_error_match'):
                        if item.get(marker):
                            seen[key][marker] = item[marker]
            merged[source] = combined
        return merged

    def _detect_concurrent_incidents(self, ranked: Dict, signals: Dict,
                                     active_cases: List[Dict]) -> List[Dict]:
        """Flag open peer cases that strongly resemble the incoming ticket."""
        alerts = []
        ticket_v = signals.get("product_version")
        ticket_kws = {k.lower() for k in signals.get("match_keywords", [])}

        for case in active_cases:
            ticket_component = normalize_component(signals.get('component'))
            case_component = normalize_component(case.get('component'))
            if ticket_component and case_component and ticket_component != case_component:
                continue
            if ticket_v and case.get('product_version') and version_family(ticket_v) != version_family(case['product_version']):
                continue
            if environment_differences(signals.get('environment'), case.get('environment', {})):
                continue
            case_kws = {k.lower() for k in case.get("match_keywords", [])}
            case_text = str(case.get("symptoms", "")).lower()
            case_tokens = set(case_text.split())

            overlap = ticket_kws & (case_kws | case_tokens)
            meaningful = overlap - {'error', 'failure', 'timeout', 'gateway', 'storage', 'auth', 'nodes', 'issue', 'problem'}
            # Require meaningful overlap: at least 3 shared technical signals
            # OR same version + at least 2 shared signals
            strong = bool(meaningful) and (len(overlap) >= 3 or (
                ticket_v and case.get("product_version") == ticket_v and len(overlap) >= 2
            ))
            case_errors = set(extract_signals(str(case.get('error_signature', '')) + ' ' + ' '.join(case.get('error_signatures', [])))['error_signatures'])
            strong = strong or bool(set(signals.get('error_signatures', [])) & case_errors)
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
                    "owner": case.get('owner') or case.get('assigned_team') or 'Not recorded',
                    "linked_bugs": [{'bug_id': bug['bug_id'], 'status': bug.get('status', 'unknown')}
                                    for bug in self.retrieval_engine.bugs if case.get('case_id') in bug.get('affected_cases', []) or bug.get('bug_id') in case.get('linked_bugs', [])],
                })
        return alerts

    def _apply_filters(self, retrieval_results: Dict, filters: Dict) -> Dict:
        """Apply filters to retrieval results."""
        filtered = {}
        for source, items in retrieval_results.items():
            filtered[source] = []
            for item in items:
                match = True
                for key, value in filters.items():
                    item_value = item.get(key)
                    if item_value is None:
                        match = False
                        break
                    # Case-insensitive string matching
                    if isinstance(item_value, str) and isinstance(value, str):
                        if value.lower() not in item_value.lower():
                            match = False
                            break
                    elif isinstance(item_value, list):
                        # For list fields, check if any item matches
                        found = False
                        for v in item_value:
                            if isinstance(v, str) and value.lower() in v.lower():
                                found = True
                                break
                        if not found:
                            match = False
                            break
                    elif item_value != value:
                        match = False
                        break
                if match:
                    filtered[source].append(item)
        return filtered

    def _is_novel_issue(self, cards: List[Dict], ranked: Dict, signals: Dict) -> bool:
        """
        Novel-issue guardrail: no card is a strong, verified match.
        When True the UI must present diagnostic playbooks only — NOT a claimed root cause.
        """
        strong = [c for c in cards
                  if c["confidence"] >= 60
                  and not c.get("diagnostic_only")
                  and c["category_label"] != "Active Case"
                  and c.get('resolution_verified', False)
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
