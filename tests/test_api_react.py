import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
from app.api import app


class ReactApiEndpointTests(unittest.TestCase):
    def test_workspace_endpoints_and_filters(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ,
            {
                'TRIAGE_DATABASE': str(Path(directory) / 'react_api.db'),
                'TRIAGE_API_KEYS': json.dumps({
                    'admin-key': {'team': 'alpha', 'role': 'admin'},
                    'viewer-key': {'team': 'alpha', 'role': 'viewer'},
                }),
            },
        ):
            client = TestClient(app)
            admin = {'Authorization': 'Bearer admin-key'}
            viewer = {'Authorization': 'Bearer viewer-key'}

            # Unauthenticated check
            self.assertEqual(client.get('/auth/me').status_code, 401)
            self.assertEqual(client.get('/records').status_code, 401)
            self.assertEqual(client.get('/insights/overview').status_code, 401)

            # Authenticated session & config
            me = client.get('/auth/me', headers=viewer)
            self.assertEqual(me.status_code, 200)
            self.assertEqual(me.json()['team'], 'alpha')
            self.assertEqual(me.json()['role'], 'viewer')

            cfg = client.get('/config', headers=viewer)
            self.assertEqual(cfg.status_code, 200)
            self.assertIn('weights', cfg.json())

            # Seed records as admin
            cases = [
                {
                    'case_id': 'CASE-101',
                    'status': 'open',
                    'severity': 'S1',
                    'product_version': 'v4.2',
                    'component': 'gateway',
                    'symptoms': 'gateway timeout under load',
                    'owner': 'alice',
                    'tags': ['urgent', 'network'],
                    'created_date': '2026-12-01',
                },
                {
                    'case_id': 'CASE-102',
                    'status': 'resolved',
                    'severity': 'S3',
                    'product_version': 'v4.2',
                    'component': 'gateway',
                    'symptoms': 'gateway timeout during sync',
                    'owner': 'bob',
                    'tags': ['sync'],
                    'created_date': '2026-12-01',
                },
            ]
            self.assertEqual(client.put('/records/cases', json=cases, headers=admin).status_code, 200)

            # Records + facets
            recs = client.get('/records', headers=viewer)
            self.assertEqual(recs.status_code, 200)
            body = recs.json()
            self.assertEqual(body['counts']['cases'], 2)
            self.assertEqual(body['counts']['open_cases'], 1)
            self.assertIn('gateway', body['facets']['components'])
            self.assertIn('urgent', body['facets']['tags'])

            # Single record lookup
            single = client.get('/records/cases/CASE-101', headers=viewer)
            self.assertEqual(single.status_code, 200)
            self.assertEqual(single.json()['record']['owner'], 'alice')
            self.assertEqual(client.get('/records/cases/MISSING', headers=viewer).status_code, 404)

            # Insights overview
            ov = client.get('/insights/overview', headers=viewer)
            self.assertEqual(ov.status_code, 200)
            self.assertEqual(ov.json()['counts']['active_cases'], 1)

            # Triage with filters (owner + tag)
            filtered = client.post(
                '/triage',
                json={
                    'problem_description': 'gateway timeout',
                    'filters': {'owner': 'alice', 'tag': 'urgent'},
                },
                headers=viewer,
            )
            self.assertEqual(filtered.status_code, 200)
            ids = [c['record_id'] for c in filtered.json()['precedent_cards']]
            self.assertIn('CASE-101', ids)
            ticket = {
                'problem_description': 'gateway timeout',
                'filters': {'owner': 'alice'},
                'ai_search': True,
            }
            with patch.dict(os.environ, {'GROQ_API_KEY': 'test-key'}), patch('groq_search._complete') as complete:
                complete.return_value = {'evidence_ids': [1]}
                response = client.post('/triage', json=ticket, headers=viewer)
                self.assertEqual(response.status_code, 200)
                result = response.json()
                self.assertEqual(result['ai_search']['status'], 'grounded')
                self.assertEqual(result['ai_search']['citations'], [
                    {'record_id': 'CASE-101', 'field': 'symptoms', 'text': 'gateway timeout under load'},
                ])
                explanation, = result['ai_search']['explanations']
                self.assertEqual(explanation['record_id'], 'CASE-101')
                self.assertEqual(explanation['evidence'], [dict(result['ai_search']['citations'][0],
                                                               shared_terms=['gateway', 'timeout'])])
                self.assertEqual(explanation['context'][0]['record'], 'v4.2')
                self.assertEqual({entry['record_id'] for entry in complete.call_args.args[2]['evidence']}, {'CASE-101'})
                for invalid in ({'evidence_ids': [999]}, {'evidence_ids': [True]},
                                {'evidence_ids': [1], 'answer': 'Invented cause'}):
                    complete.return_value = invalid
                    fallback = client.post('/triage', json=ticket, headers=viewer).json()
                    self.assertEqual(fallback['ai_search']['status'], 'unavailable')
                    self.assertEqual(fallback['ai_search']['citations'], result['ai_search']['citations'])
                    self.assertEqual(fallback['precedent_cards'], result['precedent_cards'])
                complete.return_value = {'evidence_ids': []}
                fallback = client.post('/triage', json=ticket, headers=viewer).json()['ai_search']
                self.assertEqual(fallback['status'], 'local_evidence')
                self.assertEqual(fallback['citations'], result['ai_search']['citations'])
                paraphrase = client.post('/triage', json=dict(ticket, problem_description='why is gateway timing out'),
                                          headers=viewer).json()['ai_search']
                self.assertEqual(paraphrase['status'], 'local_evidence')
                complete.side_effect = TimeoutError
                self.assertEqual(client.post('/triage', json=ticket, headers=viewer).json()['ai_search']['status'],
                                 'unavailable')
                complete.reset_mock()
                lookup = client.post('/triage', json=dict(ticket, problem_description='CASE-101'), headers=viewer)
                self.assertEqual(lookup.json()['ai_search']['status'], 'lookup')
                complete.assert_not_called()
                for query in ('banana cake recipe', 'gateway banana cake', 'gateway timeout banana cake',
                              'gateway timeout ERR-UNRELATED', 'gateway without timeout'):
                    with self.subTest(query=query):
                        unrelated = client.post('/triage', json=dict(ticket, problem_description=query), headers=viewer)
                        answer = unrelated.json()
                        self.assertEqual(answer['ai_search'], {'status': 'insufficient_evidence', 'citations': []})
                        for field in ('precedent_cards', 'search_hits', 'record_matches', 'active_cases'):
                            self.assertEqual(answer[field], [])
                wrong_version = client.post('/triage', json=dict(ticket, version='v9.9'), headers=viewer)
                self.assertEqual(wrong_version.json()['ai_search']['status'], 'insufficient_evidence')
                complete.assert_not_called()
            with patch.dict(os.environ, {'GROQ_API_KEY': ''}):
                self.assertEqual(client.post('/triage', json=ticket, headers=viewer).json()['ai_search']['status'],
                                 'not_configured')
            self.assertNotIn('CASE-102', ids)

            more_cases = [dict(cases[0], case_id=f'CASE-{number}') for number in range(201, 241)]
            self.assertEqual(client.put('/records/cases', json=more_cases, headers=admin).status_code, 200)
            with patch('groq_search._complete') as complete:
                catalog = client.post('/triage', json=dict(ticket, problem_description='all the cases data'),
                                      headers=viewer).json()
                self.assertEqual(catalog['mode'], 'catalog')
                self.assertEqual(catalog['ai_search']['status'], 'catalog')
                self.assertEqual({hit['record_id'] for hit in catalog['search_hits']},
                                 {'CASE-101', *(case['case_id'] for case in more_cases)})
                self.assertTrue(all('confidence' not in hit for hit in catalog['search_hits']))
                complete.assert_not_called()
            search = client.post('/triage', json=dict(ticket, ai_search=False), headers=viewer).json()
            self.assertEqual(len(search['search_hits']), 41)
            match = next(hit for hit in search['search_hits'] if hit['record_id'] == 'CASE-101')
            self.assertEqual(match['symptoms'], 'gateway timeout under load')
            self.assertTrue(any('timeout' in reason for reason in match['why_matched']))
            self.assertLess(len(search['precedent_cards']), len(search['search_hits']))
            scores = {hit['record_id']: hit['confidence'] for hit in search['search_hits']}
            self.assertEqual(list(scores.values()), sorted(scores.values(), reverse=True))
            for card in search['precedent_cards']:
                self.assertEqual(scores[card['record_id']], card['confidence'])


if __name__ == '__main__':
    unittest.main()
