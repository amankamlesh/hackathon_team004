"""Local configuration shared by the console and API; no network dependencies."""
import copy
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULTS = {
    'weights': {'version': .35, 'component': .20, 'keywords': .25, 'recency': .15, 'resolution': .05},
    'decay_days': {'cases': 730, 'bugs': 730, 'playbooks': 730, 'open_cases': 730},
    'routes': {'gateway': 'Gateway Support', 'auth': 'Identity Support', 'storage': 'Storage Support', 'batch_worker': 'Batch Support'},
    'cache_size': 64,
    'reference_date': '2026-12-03',
}

def load_settings():
    settings = copy.deepcopy(DEFAULTS)
    path = Path(os.environ.get('TRIAGE_CONFIG', ROOT / 'config.json'))
    if path.exists():
        supplied = json.loads(path.read_text(encoding='utf-8'))
        if set(supplied) - set(DEFAULTS):
            raise ValueError('Unknown configuration keys')
        for key, value in supplied.items():
            if isinstance(settings[key], dict):
                if not isinstance(value, dict) or set(value) - set(settings[key]):
                    raise ValueError(f'Invalid {key} settings')
                settings[key].update(value)
            else:
                settings[key] = value
    weights = settings['weights']
    if any(not isinstance(v, (float, int)) or not 0 <= v <= 1 for v in weights.values()) or abs(sum(weights.values()) - 1) > 1e-6:
        raise ValueError('Ranking weights must be nonnegative and sum to 1')
    if any(not isinstance(v, (float, int)) or v <= 0 for v in settings['decay_days'].values()):
        raise ValueError('Decay days must be positive')
    if not isinstance(settings['cache_size'], int) or not 0 <= settings['cache_size'] <= 1000:
        raise ValueError('cache_size must be between 0 and 1000')
    from datetime import date
    date.fromisoformat(settings['reference_date'])
    return settings
