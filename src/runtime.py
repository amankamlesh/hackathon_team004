"""Shared local runtime for Streamlit and FastAPI, with team isolation and caching."""
from collections import OrderedDict
from copy import deepcopy
import hashlib
import json
import logging
import os
import secrets
import threading
import time
from datetime import datetime, timezone
from settings import ROOT, load_settings
from storage import Store
from local_search import LocalIndex
from triage_service import TriageService
from learning import probability, train
from insights import knowledge_gaps, assess
from validation import audit_links
from validation import validate_signal_overrides
from groq_search import search_evidence

_cache = OrderedDict()
_lock = threading.RLock()
log = logging.getLogger('triage')
log.setLevel(logging.INFO)
if not log.handlers:
    log.addHandler(logging.StreamHandler())
log.propagate = False

def authenticate(token):
    keys = json.loads(os.environ.get('TRIAGE_API_KEYS', '{}'))
    for expected, identity in keys.items():
        if expected and secrets.compare_digest(token, expected) and identity.get('team') and identity.get('role') in ('admin', 'viewer'):
            return dict(identity)
    return None

class Runtime:
    def __init__(self, database=None):
        self.store = Store(database or os.environ.get('TRIAGE_DATABASE', str(ROOT / 'data' / 'triage.db')))

    def bootstrap_demo(self):
        if not any(self.store.load('demo').values()):
            self.store.import_json('demo', ROOT / 'data')

    def query(self, team, query, version=None, component=None, save_history=True, signal_overrides=None, *, ai_search=False, **filters):
        if not isinstance(query, str) or not query.strip() or len(query) > 100000:
            raise ValueError('Enter a nonempty query of at most 100000 characters')
        started = time.perf_counter()
        if signal_overrides is not None:
            validate_signal_overrides(signal_overrides)
        data = self.store.load(team)
        settings = load_settings()
        model = self.store.artifact(team, 'model')
        fingerprint = hashlib.sha256(json.dumps([3, data, settings, model], sort_keys=True).encode()).hexdigest()
        key = (self.store.path, team, fingerprint, query, version, component, json.dumps(signal_overrides, sort_keys=True), json.dumps(filters, sort_keys=True))
        with _lock:
            cached = key in _cache
            if cached:
                result = deepcopy(_cache[key])
                _cache.move_to_end(key)
            else:
                service = TriageService(cases_data=data['cases'], bugs_data=data['bugs'], playbooks_data=data['playbooks'])
                service.local_index = LocalIndex(service.retrieval_engine.get_all_results(), self.store.artifact(team, 'index'))
                self.store.artifact(team, 'index', service.local_index.artifact)
                result = service.triage_problem(query, version, component, signal_overrides, **filters)
                if model and model.get('ready') and result['mode'] == 'triage':
                    for card in result['precedent_cards']:
                        card['learned_relevance'] = round(probability(model['weights'], card['score_breakdown']), 3)
                    # Guardrail buckets take precedence over learned relevance.
                    result['precedent_cards'].sort(key=lambda c: (c['exact_id_match'], c['linked_id_match'], c['prioritized_peer'], c['confidence'] >= 60, c['learned_relevance']), reverse=True)
                _cache[key] = deepcopy(result)
                while len(_cache) > settings['cache_size']:
                    _cache.popitem(last=False)
        result['cache_hit'] = cached
        result['duplicate_links'] = self.store.duplicate_links(team)
        result['timestamp'] = datetime.now(timezone.utc).isoformat()
        active = [case for case in data['cases'] if case.get('status') in ('open', 'active', 'in_progress')]
        result['insights'] = assess(query, result['signals'], active, settings)
        if ai_search:
            result['ai_search'] = search_evidence(result)
            if result['ai_search']['status'] == 'insufficient_evidence':
                for field in ('precedent_cards', 'record_matches', 'search_hits', 'active_cases',
                              'concurrent_incident_alerts', 'duplicate_links'):
                    result[field] = []
                result['retrieval_summary'] = dict.fromkeys(result['retrieval_summary'], 0)
                result['insights'] = assess(query, result['signals'], [], settings)
        result['elapsed_ms'] = round((time.perf_counter() - started)*1000, 2)
        if save_history:
            self.store.record_history(team, result)
        log.info(json.dumps({'event': 'triage', 'query_hash': hashlib.sha256(query.encode()).hexdigest()[:12],
                             'elapsed_ms': result['elapsed_ms'], 'cache_hit': cached, 'cards': len(result['precedent_cards'])}))
        return result

    def feedback(self, team, query, verdict, record_id=None, version=None, component=None, signal_overrides=None, resolution_note='', applied_steps=None):
        result = self.query(team, query, version, component, save_history=False, signal_overrides=signal_overrides)
        card = next((c for c in result['precedent_cards'] if c['record_id'] == record_id), None)
        if verdict != 'knowledge_gap' and card is None:
            raise ValueError('Choose a record returned by this query')
        if verdict == 'confirmed_fix':
            if not resolution_note.strip() or not applied_steps:
                raise ValueError('A confirmed fix requires the actions applied and an observed resolution note')
            if not isinstance(applied_steps, list) or any(step not in card['next_steps'] for step in applied_steps):
                raise ValueError('Choose documented actions from the selected source')
        self.store.add_feedback(team, {'query': query, 'verdict': verdict, 'record_id': record_id,
                                      'version': version, 'component': component,
                                      'signal_overrides': signal_overrides, 'resolution_note': resolution_note,
                                      'applied_steps': applied_steps or [],
                                      'score_breakdown': card['score_breakdown'] if card else {}})

    def train(self, team):
        model = train(self.store.feedback(team))
        self.store.artifact(team, 'model', model)
        return model

    def diagnostics(self, team):
        return {'broken_links': audit_links(self.store.load(team)),
                'knowledge_gaps': knowledge_gaps(self.store.feedback(team)),
                'model': self.store.artifact(team, 'model') or {'ready': False, 'reason': 'No model trained'}}
