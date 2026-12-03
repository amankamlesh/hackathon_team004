import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from triage_service import TriageService, get_triage_service
from synthesis import SynthesisEngine
class RegressionTests(unittest.TestCase):
    def test_unified_query(self):
        result = get_triage_service().triage_problem('pool_size')
        self.assertIn('BUG-3312', [match['record_id'] for match in result['record_matches']])
        self.assertIn('precedent_cards', result)

    def test_search_all_record_details(self):
        engine = get_triage_service().retrieval_engine
        for query, expected in [('bug-3312', 'BUG-3312'), ('CASE-8934', 'CASE-8934'),
                                ('PB-109', 'PB-109'), ('HF-2211', 'BUG-3312'),
                                ('pool_size', 'BUG-3312'), ('gateway closed', 'BUG-3312')]:
            self.assertIn(expected, [m['record_id'] for m in engine.search_records(query)], query)
        self.assertFalse(engine.search_records('BUG-33120'))
        self.assertFalse(engine.search_records(''))
        self.assertFalse(engine.search_records('gateway nonexistenttoken'))

    def test_exact_bug_id_and_linked_case(self):
        result = get_triage_service().triage_problem('Please find bug-3312.')
        cards = result['precedent_cards']
        self.assertEqual(cards[0]['record_id'], 'BUG-3312')
        self.assertTrue(cards[0]['exact_id_match'])
        self.assertTrue(any(c['record_id'] == 'CASE-8934' and c['linked_id_match'] for c in cards))
        self.assertLess(cards[0]['confidence'], 60)

    def test_id_boundary(self):
        results = get_triage_service().retrieval_engine.search_by_record_id('BUG-33120')
        self.assertFalse(any(results.values()))

    def test_other_record_ids(self):
        for record_id in ('CASE-9055', 'PB-515'):
            self.assertEqual(get_triage_service().triage_problem(record_id)['precedent_cards'][0]['record_id'], record_id)

    def test_active_incident_alert_has_owner_and_linked_bug(self):
        result = get_triage_service().triage_problem(
            'Intermittent sync failures with connection reset on gateway nodes.')
        alert = next((item for item in result['concurrent_incident_alerts']
                      if item['case_id'] == 'CASE-9055'), None)
        self.assertIsNotNone(alert)
        self.assertNotEqual(alert['owner'], 'Not recorded')
        self.assertTrue(alert['linked_bugs'])
        self.assertIn(alert['linked_bugs'][0]['bug_id'], ('BUG-3501',))

    def test_duplicate_open_case(self):
        case = {'case_id':'CASE-X','status':'open','product_version':'v4.2','component':'gateway','match_keywords':['gateway','timeout']}
        s = TriageService(cases_data=[case], open_cases_data=[dict(case)])
        r = s.triage_problem('gateway timeout v4.2')
        self.assertEqual(len(r['precedent_cards']), 1)
        self.assertEqual(r['precedent_cards'][0]['category_label'], 'Active Case')
    def test_diagnostic_only(self):
        r = get_triage_service().triage_problem('Completely novel storage anomaly on v5.0 with strange memory leaks.')
        self.assertTrue(r['novel_issue'])
        self.assertTrue(next(c for c in r['precedent_cards'] if c['record_id']=='PB-515')['diagnostic_only'])
    def test_version_boundary(self):
        self.assertLess(SynthesisEngine()._confidence(25,'confirmed',{'product_version':'v4.2'},{'product_version':'v4.20','_score_breakdown':{'keywords':25}}),60)
    def test_source_steps(self):
        s = get_triage_service()
        records = {next(v for k,v in x.items() if k in ('case_id','bug_id','playbook_id')):x for group in s.retrieval_engine.get_all_results().values() for x in group}
        for c in s.triage_problem('gateway batch sync stall timeout v4.2')['precedent_cards']:
            x = records[c['record_id']]
            self.assertTrue(all(step in x.get('actions',x.get('resolution_steps',[])) for step in c['next_steps']))
if __name__ == '__main__': unittest.main()
