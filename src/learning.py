"""Small local relevance learner with query-grouped holdout and Brier evaluation.

Labels mean 'relevant precedent', never 'verified fix'. Guardrail scores stay intact.
"""
import hashlib
import math

FIELDS = ('version', 'component', 'keywords', 'recency', 'resolution')
MAXIMA = (30, 20, 25, 10, 15)

def features(breakdown):
    return [1.] + [min(1., max(0., float(breakdown.get(k, 0)) / maximum)) for k, maximum in zip(FIELDS, MAXIMA)]

def probability(weights, breakdown):
    z = max(-30, min(30, sum(w*x for w, x in zip(weights, features(breakdown)))))
    return 1 / (1 + math.exp(-z))

def train(feedback):
    # Keep only the most recent judgment per query/record, preventing duplicate weighting.
    unique = {}
    for entry in feedback:
        if entry.get('verdict') in ('helpful', 'not_helpful') and entry.get('score_breakdown') and entry.get('record_id'):
            unique[(entry.get('query', '').strip().casefold(), entry.get('version'), entry.get('component'), entry['record_id'])] = entry
    rows = list(unique.values())
    queries = sorted({r['query'].strip().casefold() for r in rows}, key=lambda q: hashlib.sha256(q.encode()).hexdigest())
    if len(rows) < 20 or len(queries) < 5:
        return {'ready': False, 'reason': 'Need at least 20 distinct query/record labels across 5 queries.', 'labels': len(rows)}
    holdout = set(queries[::5])
    test = [r for r in rows if r['query'].strip().casefold() in holdout]
    fit = [r for r in rows if r['query'].strip().casefold() not in holdout]
    if any(len({r['verdict'] for r in group}) < 2 for group in (fit, test)):
        return {'ready': False, 'reason': 'Both positive and negative labels are required in training and query-held-out evaluation.'}
    weights = [0.] * 6
    for _ in range(500):
        gradient = [0.] * 6
        for row in fit:
            error = probability(weights, row['score_breakdown']) - (row['verdict'] == 'helpful')
            for i, x in enumerate(features(row['score_breakdown'])):
                gradient[i] += error * x
        weights = [w - .25 * (g / len(fit) + (.01*w if i else 0)) for i, (w, g) in enumerate(zip(weights, gradient))]
    prevalence = sum(r['verdict'] == 'helpful' for r in fit) / len(fit)
    brier = sum((probability(weights, r['score_breakdown']) - (r['verdict'] == 'helpful'))**2 for r in test) / len(test)
    baseline = sum((prevalence - (r['verdict'] == 'helpful'))**2 for r in test) / len(test)
    return {'ready': brier < baseline, 'weights': weights, 'labels': len(rows), 'train_count': len(fit), 'holdout_count': len(test),
            'brier': round(brier, 5), 'baseline_brier': round(baseline, 5),
            'reason': 'Eligible for local relevance reranking' if brier < baseline else 'Did not outperform the constant baseline; model remains inactive.'}
