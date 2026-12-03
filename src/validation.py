"""Validate source shapes before atomic ingestion, with link audits separately."""
from datetime import datetime
import re

IDS = {'cases': 'case_id', 'bugs': 'bug_id', 'playbooks': 'playbook_id'}
STATUSES = {'cases': {'resolved', 'open', 'active', 'in_progress', 'closed', 'no_response'},
            'bugs': {'closed', 'resolved', 'open', 'active', 'fix_in_progress', 'under_investigation', 'done'},
            'playbooks': {'approved', 'draft', 'archived'}}

def validate_records(source, records):
    if source not in IDS or not isinstance(records, list):
        raise ValueError('Expected a list of records for a valid source')
    seen = set()
    for item in records:
        if not isinstance(item, dict):
            raise ValueError('Each record must be an object')
        key = item.get(IDS[source])
        if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', key):
            raise ValueError(f'Invalid {IDS[source]}')
        if key.casefold() in seen:
            raise ValueError(f'Duplicate ID: {key}')
        seen.add(key.casefold())
        if any(k.startswith('_') for k in item):
            raise ValueError('Internal fields cannot be imported')
        for field in ('status', 'verification_status', 'component', 'product_version', 'title', 'summary', 'root_cause', 'error_signature', 'created_date', 'severity', 'purpose', 'sla_due_at', 'owner', 'assigned_team', 'resolution_evidence'):
            if field in item and not isinstance(item[field], str):
                raise ValueError(f'{key}: {field} must be text')
        if 'symptoms' in item and not isinstance(item['symptoms'], str):
            raise ValueError(f'{key}: symptoms must be text')
        if 'status' in item and item['status'] not in STATUSES[source]:
            raise ValueError(f'{key}: invalid status')
        if 'verification_status' in item and item['verification_status'] not in {'confirmed', 'approved', 'verified', 'active', 'draft', 'unverified', 'unknown', 'open', 'in_progress'}:
            raise ValueError(f'{key}: invalid verification status')
        if 'severity' in item and item['severity'] not in {'S1', 'S2', 'S3', 'S4'}:
            raise ValueError(f'{key}: severity must be S1..S4')
        for field in ('match_keywords', 'resolution_steps', 'actions', 'affected_cases', 'applicable_cases', 'error_signatures', 'linked_bugs'):
            if field in item and (not isinstance(item[field], list) or not all(isinstance(v, str) for v in item[field])):
                raise ValueError(f'{key}: {field} must be a list of strings')
        for field in ('environment', 'resource_state'):
            if field in item and (not isinstance(item[field], dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in item[field].items())):
                raise ValueError(f'{key}: {field} must map text keys to text values')
        if source == 'playbooks' and item.get('purpose') in ('resolution', 'mitigation') and item.get('verification_status') in ('approved', 'confirmed', 'verified') and not item.get('resolution_evidence', '').strip():
            raise ValueError(f'{key}: approved resolution playbooks require resolution_evidence')
        for field in ('created_date', 'sla_due_at'):
            if item.get(field):
                try:
                    parsed = datetime.fromisoformat(item[field].replace('Z', '+00:00'))
                    if field == 'sla_due_at' and parsed.tzinfo is None:
                        raise ValueError('timezone required')
                except ValueError as exc:
                    raise ValueError(f'{key}: invalid {field}; use ISO format (SLA requires timezone)') from exc

def audit_links(data):
    ids = {x['case_id'] for x in data['cases']}
    return [{'record_id': item[IDS[source]], 'missing_case': linked}
            for source, field in (('bugs', 'affected_cases'), ('playbooks', 'applicable_cases'))
            for item in data[source] for linked in item.get(field, []) if linked not in ids]

def validate_signal_overrides(overrides):
    if not isinstance(overrides, dict) or set(overrides) - {'symptoms', 'error_signatures', 'environment', 'resource_state', 'recent_changes'}:
        raise ValueError('Unsupported signal override fields')
    for key, value in overrides.items():
        if key in ('environment', 'resource_state'):
            if not isinstance(value, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in value.items()):
                raise ValueError(f'{key} must be an object of text values')
        elif not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise ValueError(f'{key} must be a list of strings')
