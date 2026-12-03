import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT))
from runtime import Runtime, authenticate
from validation import validate_records, audit_links
from local_search import LocalIndex
from grounding import validate_claims
from insights import assess, knowledge_gaps
from learning import train
from settings import load_settings

class LocalFeatureTests(unittest.TestCase):
    def test_atomic_validation_and_cache_invalidation(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Runtime(Path(directory) / 'test.db')
            runtime.store.upsert('a', 'cases', [{'case_id': 'CASE-1', 'status': 'resolved', 'symptoms': 'old'}])
            first = runtime.query('a', 'CASE-1')
            self.assertEqual(first['precedent_cards'][0]['match_label'], 'Exact ID match')
            self.assertTrue(runtime.query('a', 'CASE-1')['cache_hit'])
            self.assertFalse(runtime.query('b', 'CASE-1')['precedent_cards'])
            runtime.store.upsert('a', 'cases', [{'case_id': 'CASE-1', 'status': 'resolved', 'symptoms': 'new'}])
            self.assertEqual(runtime.query('a', 'CASE-1')['precedent_cards'][0]['source_record']['symptoms'], 'new')
            with self.assertRaises(ValueError):
                runtime.store.upsert('a', 'cases', [{'case_id': 'CASE-2'}, {'case_id': 'CASE-3', 'resolution_steps': 'bad'}])
            self.assertEqual(len(runtime.store.load('a')['cases']), 1)
            self.assertIsNotNone(runtime.store.artifact('a', 'index'))

    def test_local_synonyms_persistence_and_invalidation(self):
        sources = {'cases': [{'case_id': 'C', 'symptoms': 'gateway stalled'}]}
        index = LocalIndex(sources)
        self.assertEqual(index.search('gateway frozen')['cases'][0]['case_id'], 'C')
        restored = LocalIndex(sources, json.loads(json.dumps(index.artifact)))
        self.assertEqual(restored.search('frozen'), index.search('frozen'))
        updated = LocalIndex({'cases': [{'case_id': 'D', 'symptoms': 'disk error'}]}, index.artifact)
        self.assertEqual(updated.search('disk')['cases'][0]['case_id'], 'D')

    def test_validation(self):
        for records in ([{'case_id': 'C', 'severity': 'S9'}], [{'case_id': 'C', 'created_date': 'yesterday'}],
                        [{'case_id': 'C'}, {'case_id': 'c'}], [{'case_id': 'C', '_rank_score': 100}]):
            with self.assertRaises(ValueError):
                validate_records('cases', records)
        self.assertEqual(audit_links({'cases': [], 'bugs': [{'bug_id': 'B', 'affected_cases': ['C']}], 'playbooks': []})[0]['missing_case'], 'C')

    def test_grounding_rejects_invented_claims(self):
        records = {'C': {'root_cause': 'documented cause'}}
        self.assertTrue(validate_claims([{'record_id': 'C', 'field': 'root_cause', 'text': 'documented cause'}], records))
        self.assertFalse(validate_claims([{'record_id': 'C', 'field': 'root_cause', 'text': 'invented cause'}], records))

    def test_authentication_and_insights(self):
        with patch.dict(os.environ, {'TRIAGE_API_KEYS': json.dumps({'test-token': {'team': 'a', 'role': 'viewer'}})}):
            self.assertEqual(authenticate('test-token')['team'], 'a')
            self.assertIsNone(authenticate('wrong'))
        cases = [{'case_id': 'C1', 'component': 'gateway', 'product_version': 'v4.2', 'symptoms': 'gateway timeout', 'sla_due_at': '2020-01-01T00:00:00Z'},
                 {'case_id': 'C2', 'component': 'gateway', 'product_version': 'v4.2', 'symptoms': 'gateway timeout'}]
        result = assess('complete outage', {'component': 'gateway'}, cases, load_settings())
        self.assertEqual(result['suggested_severity'], 'S1')
        self.assertEqual(result['sla'][0]['status'], 'overdue')
        self.assertEqual(len(result['incident_clusters']), 1)

    def test_confirmed_fix_feedback_requires_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Runtime(Path(directory) / 'feedback.db')
            runtime.store.upsert('a', 'bugs', [{
                'bug_id': 'BUG-1', 'status': 'closed', 'verification_status': 'confirmed',
                'symptoms': 'gateway timeout', 'resolution_steps': ['Restart gateway']
            }])
            with self.assertRaises(ValueError):
                runtime.feedback('a', 'BUG-1', 'confirmed_fix', 'BUG-1')
            runtime.feedback('a', 'BUG-1', 'confirmed_fix', 'BUG-1',
                             resolution_note='Timeout resolved after restart',
                             applied_steps=['Restart gateway'])
            entry = runtime.store.feedback('a')[0]
            self.assertEqual(entry['verdict'], 'confirmed_fix')

    def test_learning_and_gap_drafts(self):
        self.assertFalse(train([])['ready'])
        labels = []
        for i in range(30):
            for relevant in (False, True):
                labels.append({'query': f'q{i}', 'record_id': str(relevant), 'verdict': 'helpful' if relevant else 'not_helpful',
                               'score_breakdown': {'keywords': 25 if relevant else 0}})
        model = train(labels)
        self.assertTrue(model['ready'])
        self.assertLess(model['brier'], model['baseline_brier'])
        gaps = knowledge_gaps([{'feedback_id': 1, 'query': 'gateway frozen', 'verdict': 'knowledge_gap'}])
        self.assertEqual(gaps[0]['draft']['actions'], [])
        self.assertEqual(gaps[0]['draft']['status'], 'draft')

    def test_api_auth_and_team_isolation(self):
        from fastapi.testclient import TestClient
        from app.api import app
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
            'TRIAGE_DATABASE': str(Path(directory) / 'api.db'),
            'TRIAGE_API_KEYS': json.dumps({'admin-key': {'team': 'a', 'role': 'admin'}, 'viewer-key': {'team': 'b', 'role': 'viewer'}})
        }):
            client = TestClient(app)
            self.assertEqual(client.post('/triage', json={'problem_description': 'CASE-1'}).status_code, 401)
            admin = {'Authorization': 'Bearer admin-key'}
            viewer = {'Authorization': 'Bearer viewer-key'}
            payload = [{'case_id': 'CASE-1', 'status': 'resolved'}]
            self.assertEqual(client.put('/records/cases', json=payload, headers=viewer).status_code, 403)
            self.assertEqual(client.put('/records/cases', json=payload, headers=admin).status_code, 200)
            self.assertFalse(client.post('/triage', json={'problem_description': 'CASE-1'}, headers=viewer).json()['precedent_cards'])
            self.assertEqual(client.post('/triage', json={'problem_description': '   '}, headers=admin).status_code, 422)
            self.assertEqual(client.post('/triage', json={'problem_description': 'CASE-1'}, headers=admin).json()['precedent_cards'][0]['match_label'], 'Exact ID match')
            invalid_feedback = {'query': 'CASE-1', 'verdict': 'invented_verdict'}
            self.assertEqual(client.post('/feedback', json=invalid_feedback, headers=admin).status_code, 422)

    def test_single_input_ui_lookup(self):
        from streamlit.testing.v1 import AppTest
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {'TRIAGE_DATABASE': str(Path(directory)/'ui.db'), 'TRIAGE_API_KEYS': ''}):
            app = AppTest.from_file(str(ROOT / 'app' / 'main.py')).run(timeout=20)
            self.assertFalse(app.exception)
            app.text_area[0].input('CASE-8934')
            next(button for button in app.button if button.label == 'Search evidence').click()
            app.run(timeout=20)
            self.assertFalse(app.exception)
            result = app.session_state['triage_result']
            self.assertEqual(result['mode'], 'lookup')
            self.assertEqual(result['precedent_cards'][0]['record_id'], 'CASE-8934')
            self.assertEqual(result['precedent_cards'][0]['match_label'], 'Exact ID match')
            self.assertFalse(any('No strong verified' in warning.value for warning in app.warning))
            app.session_state['triage_result'] = {'precedent_cards': [], 'signals': {}}
            app.run(timeout=20)
            self.assertFalse(app.exception)
            self.assertTrue(any('assistant was updated' in message.value for message in app.info))

if __name__ == '__main__':
    unittest.main()
