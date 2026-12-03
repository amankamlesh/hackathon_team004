"""Team-scoped API; configure TRIAGE_API_KEYS to access protected routes."""
import os
import json
import secrets
from pathlib import Path
import sys
from fastapi import FastAPI, Depends, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import Literal
from pydantic import BaseModel, Field
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from runtime import Runtime, authenticate
from storage import Store
from settings import load_settings
from insights import assess

ALLOWED_FILTERS = {
    'owner', 'customer', 'severity', 'environment',
    'deployment_type', 'root_cause_category', 'tags', 'tag'
}

def principal(authorization: str = Header(default='')):
    identity = authenticate(authorization.removeprefix('Bearer ')) if authorization.startswith('Bearer ') else None
    if identity:
        if identity['team'] == 'demo':
            Runtime().bootstrap_demo()
        return identity
    raise HTTPException(401, 'Valid Bearer token required')

def database():
    return Runtime().store

app = FastAPI(title='Case Intelligence & Precedent Finder')
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        'http://127.0.0.1:5173', 'http://localhost:5173',
        'http://127.0.0.1:4173', 'http://localhost:4173',
        'http://127.0.0.1:3000', 'http://localhost:3000',
    ],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

class Ticket(BaseModel):
    problem_description: str = Field(min_length=1, max_length=100000)
    version: str | None = None
    component: str | None = None
    signal_overrides: dict | None = None
    filters: dict[str, str] | None = None
    ai_search: bool = False

@app.get('/health')
def health():
    return {'status': 'UP'}

@app.get('/auth/me')
def auth_me(identity=Depends(principal)):
    return {'team': identity['team'], 'role': identity['role'], 'database': str(database().path)}

@app.get('/config')
def get_config(identity=Depends(principal)):
    return load_settings()

@app.post('/triage')
def triage(ticket: Ticket, identity=Depends(principal)):
    try:
        clean_filters = {}
        for k, v in (ticket.filters or {}).items():
            if k in ALLOWED_FILTERS and isinstance(v, str) and v.strip():
                clean_filters['tags' if k == 'tag' else k] = v.strip()
        return Runtime().query(
            identity['team'],
            ticket.problem_description,
            ticket.version,
            ticket.component,
            signal_overrides=ticket.signal_overrides,
            ai_search=ticket.ai_search,
            **clean_filters,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

@app.get('/history')
def history(identity=Depends(principal)):
    return database().history(identity['team'])

@app.get('/records')
def list_records(identity=Depends(principal)):
    data = database().load(identity['team'])
    all_records = data['cases'] + data['bugs'] + data['playbooks']
    facets = {
        'components': sorted({str(r['component']) for r in all_records if r.get('component')}),
        'versions': sorted({str(r['product_version']) for r in all_records if r.get('product_version')}),
        'severities': sorted({str(r['severity']) for r in all_records if r.get('severity')}),
        'owners': sorted({str(r['owner']) for r in all_records if r.get('owner')}),
        'customers': sorted({str(r['customer']) for r in all_records if r.get('customer')}),
        'environments': sorted({str(r['environment']) for r in all_records if isinstance(r.get('environment'), str) and r.get('environment')}),
        'deployment_types': sorted({str(r['deployment_type']) for r in all_records if r.get('deployment_type')}),
        'root_cause_categories': sorted({str(r['root_cause_category']) for r in all_records if r.get('root_cause_category')}),
        'tags': sorted({str(t) for r in all_records for t in (r.get('tags') or []) if t}),
        'statuses': sorted({str(r['status']) for r in all_records if r.get('status')}),
        'verification_statuses': sorted({str(r['verification_status']) for r in all_records if r.get('verification_status')}),
    }
    return {
        'cases': data['cases'],
        'bugs': data['bugs'],
        'playbooks': data['playbooks'],
        'facets': facets,
        'counts': {
            'cases': len(data['cases']),
            'open_cases': sum(1 for c in data['cases'] if c.get('status') in ('open', 'active', 'in_progress')),
            'bugs': len(data['bugs']),
            'playbooks': len(data['playbooks']),
        },
    }

@app.get('/records/{source}/{record_id}')
def get_record(source: str, record_id: str, identity=Depends(principal)):
    if source not in Store.SOURCES:
        raise HTTPException(404, 'Unknown source')
    id_key = Store.SOURCES[source]
    data = database().load(identity['team'])
    record = next((item for item in data[source] if item.get(id_key) == record_id), None)
    if not record:
        raise HTTPException(404, f'{record_id} not found')
    return {'source': source, 'record': record}

@app.get('/insights/overview')
def insights_overview(identity=Depends(principal)):
    rt = Runtime()
    data = rt.store.load(identity['team'])
    settings = load_settings()
    active_cases = [c for c in data['cases'] if c.get('status') in ('open', 'active', 'in_progress')]
    active_bugs = [b for b in data['bugs'] if b.get('status') not in ('closed', 'resolved', 'done', 'wont_fix')]
    operational = assess('', {}, active_cases, settings)
    feedback_rows = rt.store.feedback(identity['team'])
    verdict_counts = {}
    for row in feedback_rows:
        v = row.get('verdict', 'unknown')
        verdict_counts[v] = verdict_counts.get(v, 0) + 1
    return {
        'active_cases': active_cases,
        'active_bugs': active_bugs,
        'incident_clusters': operational['incident_clusters'],
        'sla': operational['sla'],
        'sla_note': operational['sla_note'],
        'duplicate_links': rt.store.duplicate_links(identity['team']),
        'feedback_summary': {'total': len(feedback_rows), 'by_verdict': verdict_counts},
        'counts': {
            'cases': len(data['cases']),
            'active_cases': len(active_cases),
            'bugs': len(data['bugs']),
            'active_bugs': len(active_bugs),
            'playbooks': len(data['playbooks']),
        },
    }

@app.put('/records/{source}')
def ingest(source: str, records: list[dict], identity=Depends(principal)):
    if identity.get('role') != 'admin':
        raise HTTPException(403, 'Admin role required')
    if source not in Store.SOURCES:
        raise HTTPException(404, 'Unknown source')
    try:
        return {'upserted': database().upsert(identity['team'], source, records)}
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc

class Feedback(BaseModel):
    query: str = Field(min_length=1, max_length=100000)
    verdict: Literal['helpful', 'not_helpful', 'knowledge_gap', 'confirmed_fix']
    record_id: str | None = None
    version: str | None = None
    component: str | None = None
    signal_overrides: dict | None = None
    resolution_note: str = ''
    applied_steps: list[str] | None = None

@app.post('/feedback')
def feedback(entry: Feedback, identity=Depends(principal)):
    try:
        Runtime().feedback(identity['team'], **entry.model_dump())
        return {'saved': True}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

@app.get('/diagnostics')
def diagnostics(identity=Depends(principal)):
    if identity['role'] != 'admin':
        raise HTTPException(403, 'Admin role required')
    return Runtime().diagnostics(identity['team'])

@app.post('/train')
def train_model(identity=Depends(principal)):
    if identity['role'] != 'admin':
        raise HTTPException(403, 'Admin role required')
    return Runtime().train(identity['team'])

class DuplicateLink(BaseModel):
    case_id: str
    peer_id: str
    note: str = Field(min_length=1, max_length=2000)

@app.post('/duplicate-links')
def link_duplicates(link: DuplicateLink, identity=Depends(principal)):
    try:
        database().link_duplicates(identity['team'], link.case_id, link.peer_id, link.note, identity.get('name', identity['role']))
        return {'saved': True}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

@app.get('/duplicate-links')
def duplicate_links(identity=Depends(principal)):
    return database().duplicate_links(identity['team'])
