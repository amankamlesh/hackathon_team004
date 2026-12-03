"""Conservative evidence helpers shared by extraction, alerts and guidance."""
import re

def negated(text, start):
    """Check the preceding clause; reset at contrast or sentence boundaries."""
    prefix = re.split(r'[.;!?\n]|\b(?:but|however|although|yet)\b', text[:start].lower())[-1]
    prefix = re.sub(r'\bnot only\b', '', prefix)
    following = text[start:start+90].lower()
    ruled_out = re.match(r'\w+(?:\s+\w+){0,2}\s+(?:(?:was|is|were|are)\s+)?(?:ruled out|not observed|not present|absent)\b', following)
    return bool(ruled_out or re.search(r'\b(?:no|not|without|never|denies|denied)\b(?:\W+\w+){0,6}\W*$', prefix))

def version_family(value):
    match = re.match(r'v?(\d+)\.(\d+)', (value or '').strip().lower())
    return match.groups() if match else None

def environment_differences(ticket, record):
    if not isinstance(ticket, dict) or not isinstance(record, dict):
        return []
    return [f'ENVIRONMENT MISMATCH: {key}: ticket={value}, precedent={record[key]}'
            for key, value in (ticket or {}).items() if value and record.get(key) and str(value).casefold() != str(record[key]).casefold()]

def resolution_evidence(item, playbook=False):
    """Approval is not proof of a fix. Unknown playbook purpose is diagnostic."""
    verified = item.get('verification_status') in ('confirmed', 'verified', 'approved')
    if playbook:
        return verified and item.get('purpose') in ('resolution', 'mitigation') and bool(item.get('resolution_evidence')) and bool(item.get('actions'))
    return verified and item.get('status') in ('resolved', 'closed', 'done') and item.get('resolution_outcome') != 'no_response' and bool(item.get('resolution_steps'))
