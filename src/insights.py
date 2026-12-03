"""Explainable local operational hints; no trained severity/SLA predictions."""
from datetime import datetime, timezone
from local_search import tokens
from taxonomy import normalize_component
from evidence import negated
import re

def cluster_incidents(cases):
    groups = []
    for case in sorted(cases, key=lambda x: x.get('case_id', '')):
        terms = set(tokens(case.get('symptoms', '')))
        component = normalize_component(case.get('component'))
        group = next((g for g in groups if component == g['component'] and g['version'] == case.get('product_version')
                      and terms and len(terms & g['terms']) / len(terms | g['terms']) >= .5), None)
        if group is None:
            group = {'component': component, 'version': case.get('product_version'), 'terms': terms, 'case_ids': []}
            groups.append(group)
        group['case_ids'].append(case.get('case_id'))
    return [{k: v for k, v in group.items() if k != 'terms'} for group in groups if len(group['case_ids']) >= 2]

def assess(text, signals, cases, settings, now=None):
    lowered = text.lower()
    severity, reason = 'Unassessed', 'Insufficient impact information; confirm with the customer.'
    for phrase, level in [('data loss', 'S1'), ('complete outage', 'S1'), ('all users', 'S2'), ('intermittent', 'S3'), ('cosmetic', 'S4')]:
        if any(not negated(lowered, m.start()) for m in re.finditer(re.escape(phrase), lowered)):
            severity, reason = level, f'Ticket contains "{phrase}". Rule-based suggestion; confirm impact.'
            break
    now = now or datetime.now(timezone.utc)
    sla = []
    for case in cases:
        due = case.get('sla_due_at')
        if not due:
            continue
        try:
            deadline = datetime.fromisoformat(due.replace('Z', '+00:00'))
            if deadline.tzinfo is None:
                continue
            hours = (deadline - now).total_seconds() / 3600
        except ValueError:
            continue
        sla.append({'case_id': case['case_id'], 'hours_remaining': round(hours, 2),
                    'status': 'overdue' if hours < 0 else 'due within 4 hours' if hours <= 4 else 'within deadline'})
    component = normalize_component(signals.get('component'))
    return {'suggested_severity': severity, 'severity_reason': reason,
            'suggested_team': settings['routes'].get(component, 'Manual routing required'),
            'routing_basis': f'Configured component mapping: {component or "unknown"}',
            'sla': sla, 'sla_note': 'Deadline rules only; no breach probability. Records without SLA deadlines are omitted.',
            'incident_clusters': cluster_incidents(cases)}

def knowledge_gaps(feedback):
    groups = []
    for row in feedback:
        if row.get('verdict') != 'knowledge_gap':
            continue
        terms = set(tokens(row.get('query', '')))
        group = next((g for g in groups if terms and len(terms & g['terms']) / len(terms | g['terms']) >= .35), None)
        if group is None:
            group = {'terms': terms, 'queries': [], 'feedback_ids': []}
            groups.append(group)
        group['queries'].append(row.get('query', ''))
        group['feedback_ids'].append(row.get('feedback_id'))
    return [{'title': 'Knowledge gap: ' + ' '.join(sorted(g['terms'])[:6]),
             'examples': g['queries'], 'feedback_ids': g['feedback_ids'],
             'draft': {'playbook_id': 'PB-GAP-' + str(g['feedback_ids'][0]), 'title': 'Review: ' + g['queries'][0][:100],
                       'summary': 'Unresolved customer reports; human investigation required.',
                       'status': 'draft', 'verification_status': 'draft', 'purpose': 'diagnostic',
                       'actions': [], 'match_keywords': sorted(g['terms'])[:15]}}
            for g in groups]
