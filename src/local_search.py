"""Offline sparse TF-IDF index with synonym expansion and reciprocal-rank fusion.

No model downloads. This is lexical/vector hybrid search, not neural embeddings.
The serializable index is fingerprinted against source content and persisted by runtime.
"""
from collections import Counter
import hashlib
import json
import math
import re

GROUPS = [('stall', 'stalls', 'stalled', 'stuck', 'freeze', 'frozen', 'hang', 'hanging'),
          ('timeout', 'timeouts', 'timedout'), ('failure', 'failures', 'failed', 'failing'),
          ('crash', 'crashes', 'crashed'), ('auth', 'authentication', 'login', 'signin'),
          ('storage', 'disk'), ('reset', 'resets', 'disconnect', 'disconnected'),
          ('leak', 'leaks', 'leaking')]
CANONICAL = {word: group[0] for group in GROUPS for word in group}
STOP = {'the', 'and', 'our', 'with', 'for', 'this', 'that', 'from', 'after', 'since', 'please', 'show', 'find', 'details', 'about', 'what', 'are', 'can', 'you'}

# Domain vocabulary bridges are candidate hints, never proof of a root cause.
CONCEPTS = {
    'export_pipeline': ('export', 'reports', 'report', 'csv', 'serializer', 'serialization'),
    'worker_capacity': ('thread-pool', 'thread pool', 'pool exhaustion', 'starvation', 'deadlock', 'stalls', 'hang', 'frozen'),
    'identity_validation': ('sign in', 'login', 'authentication', 'token validator', 'identity provider'),
    'transport_interrupt': ('connection reset', 'disconnect', 'socket closed', 'tcp reset'),
}

def concepts(text):
    lowered = str(text).lower()
    return {name for name, phrases in CONCEPTS.items() if any(re.search(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', lowered) for phrase in phrases)}

def tokens(text):
    return [CANONICAL.get(t, t) for t in re.findall(r'[a-z0-9_]+(?:[.-][a-z0-9_]+)*', str(text).lower()) if len(t) > 1 and t not in STOP] + ['concept:' + name for name in sorted(concepts(text))]

def record_text(item):
    def flatten(value):
        if isinstance(value, dict):
            return ' '.join(flatten(v) for k, v in value.items() if not k.startswith('_'))
        if isinstance(value, list):
            return ' '.join(flatten(v) for v in value)
        return str(value or '')
    return flatten(item)

class LocalIndex:
    def __init__(self, sources, artifact=None):
        self.records = [(source, item) for source, records in sources.items() for item in records]
        fingerprint = hashlib.sha256(json.dumps(self.records, sort_keys=True).encode()).hexdigest()
        if artifact and artifact.get('fingerprint') == fingerprint and artifact.get('version') == 2:
            self.artifact = artifact
            return
        docs = [Counter(tokens(record_text(item))) for _, item in self.records]
        frequencies = Counter(term for doc in docs for term in doc)
        idf = {term: math.log((1 + len(docs)) / (1 + count)) + 1 for term, count in frequencies.items()}
        vectors = [self.vector(doc, idf) for doc in docs]
        self.artifact = {'version': 2, 'fingerprint': fingerprint, 'idf': idf, 'vectors': vectors}

    @staticmethod
    def vector(counts, idf):
        weights = {term: (1 + math.log(count)) * idf[term] for term, count in counts.items() if term in idf}
        norm = math.sqrt(sum(v*v for v in weights.values())) or 1
        return {term: value / norm for term, value in weights.items()}

    def search(self, query, limit=30):
        query_tokens = tokens(query)
        qvector = self.vector(Counter(query_tokens), self.artifact['idf'])
        lexical, vector = [], []
        for i, (_, item) in enumerate(self.records):
            overlap = len(set(query_tokens) & set(tokens(record_text(item))))
            similarity = sum(value * self.artifact['vectors'][i].get(term, 0) for term, value in qvector.items())
            if overlap:
                lexical.append((i, overlap))
            if similarity > 0:
                vector.append((i, similarity))
        fused = Counter()
        for ranking in (lexical, vector):
            for rank, (i, _) in enumerate(sorted(ranking, key=lambda x: (-x[1], x[0])), 1):
                fused[i] += 1 / (60 + rank)
        results = {source: [] for source in ('cases', 'bugs', 'playbooks', 'open_cases')}
        for i, score in fused.most_common(limit):
            source, item = self.records[i]
            results[source].append(dict(item, _hybrid_score=score))
        return results
