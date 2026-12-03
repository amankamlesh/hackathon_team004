"""Run the local golden set; report retrieval metrics and fail critical regressions."""
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from triage_service import TriageService

def evaluate(service, examples, k=5):
    rows = []
    errors = []
    for example in examples:
        result = service.triage_problem(example['query'])
        ids = [c['record_id'] for c in result['precedent_cards']]
        relevant = set(example['relevant'])
        hits = sum(record in relevant for record in ids[:k])
        reciprocal = next((1/rank for rank, record in enumerate(ids, 1) if record in relevant), 0)
        rows.append({'query': example['query'], 'precision_at_k': hits/k, 'recall_at_k': hits/len(relevant) if relevant else None, 'reciprocal_rank': reciprocal})
        if example.get('top') and (not ids or ids[0] != example['top']):
            errors.append('Wrong first result: ' + example['query'])
        if example.get('empty') and ids:
            errors.append('Unknown ID returned unrelated records')
        if example.get('novel') and not result['novel_issue']:
            errors.append('Novel guardrail failed')
        if relevant and not hits:
            errors.append('No relevant results in top five: ' + example['query'])
    positive = [r for r in rows if r['recall_at_k'] is not None]
    return {'k': k, 'precision_at_k': sum(r['precision_at_k'] for r in positive)/len(positive),
            'mrr': sum(r['reciprocal_rank'] for r in positive)/len(positive), 'rows': rows, 'errors': errors}

if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    report = evaluate(TriageService.from_data_dir(root / 'data'), json.loads((root / 'tests' / 'golden.json').read_text()))
    print(json.dumps(report, indent=2))
    sys.exit(bool(report['errors']))
