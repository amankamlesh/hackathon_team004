"""Small, explicit support vocabulary; aliases never change source records."""
ALIASES = {'batch sync': 'batch_worker', 'batch worker': 'batch_worker',
           'authentication': 'auth', 'identity': 'auth', 'disk': 'storage'}

def normalize_component(value):
    value = (value or '').strip().lower()
    return ALIASES.get(value, value)
