"""Extractive claims with field-level citations and deterministic validation."""

def claims_for(record, record_id):
    """Extract claims from a record for citation and verification.

    Supports both traditional fields and new extended fields from the expanded data schema.
    """
    claims = []

    # Core fields (present in all record types)
    core_fields = ('title', 'summary', 'symptoms', 'error_signature', 'error_signatures',
                   'root_cause', 'resolution_steps', 'actions')
    for field in core_fields:
        value = record.get(field)
        values = value if isinstance(value, list) else [value] if value else []
        claims.extend({'record_id': record_id, 'field': field, 'text': text} for text in values if isinstance(text, str))

    # Extended fields for cases, bugs, and open_cases
    extended_fields = (
        'owner', 'team', 'customer', 'environment', 'deployment_type',
        'impact', 'root_cause_category', 'tags', 'severity', 'status',
        'verification_status', 'product_version', 'component',
        'fix_version', 'workaround', 'regression_window'
    )
    for field in extended_fields:
        value = record.get(field)
        if value is None:
            continue
        if isinstance(value, list):
            values = [str(v) for v in value if v]
        else:
            values = [str(value)] if value else []
        claims.extend({'record_id': record_id, 'field': field, 'text': text} for text in values if text)

    # Playbook-specific fields
    playbook_fields = ('purpose', 'category', 'prerequisites', 'diagnostic_steps', 'verification_steps',
                       'risk_level', 'estimated_duration', 'escalation_path')
    for field in playbook_fields:
        value = record.get(field)
        if value is None:
            continue
        if isinstance(value, list):
            values = [str(v) for v in value if v]
        else:
            values = [str(value)] if value else []
        claims.extend({'record_id': record_id, 'field': field, 'text': text} for text in values if text)

    # Affected/applicable/linked items
    link_fields = ('affected_cases', 'applicable_cases', 'linked_bugs', 'linked_playbooks', 'related_cases')
    for field in link_fields:
        value = record.get(field)
        if value and isinstance(value, list):
            claims.extend({'record_id': record_id, 'field': field, 'text': str(v)} for v in value if v)

    return claims


def validate_claims(claims, records):
    """Validate that every claim text exists in the referenced record's field."""
    for claim in claims:
        record = records.get(claim.get('record_id'))
        if record is None:
            return False
        field = claim.get('field')
        value = record.get(field)
        claim_text = claim.get('text')

        # Handle list values
        if isinstance(value, list):
            if claim_text not in [str(v) for v in value if v]:
                return False
        elif value is not None:
            if claim_text != str(value):
                return False
        else:
            # Field doesn't exist in record
            return False
    return True


def report_text(result):
    """Generate a human-readable triage report from the result dict."""
    lines = ['Case Intelligence report', 'Query: ' + result.get('query', ''), '']
    for card in result.get('precedent_cards', []):
        lines.append(f"[{card['record_id']}] {card['category_label']} — {card['match_label']}")
        for claim in card.get('claims', []):
            lines.append(f"{claim['field']}: {claim['text']} [{claim['record_id']}]")
        lines.extend(card.get('key_differences', []))
        lines.append('')
    return '\n'.join(lines)


def extract_structured_claims(record, record_id):
    """Extract claims grouped by category for structured reporting."""
    return {
        'identity': _extract_claims(record, record_id, ['case_id', 'bug_id', 'playbook_id', 'title']),
        'metadata': _extract_claims(record, record_id, [
            'product_version', 'component', 'severity', 'status', 'verification_status',
            'owner', 'team', 'customer', 'environment', 'deployment_type'
        ]),
        'problem': _extract_claims(record, record_id, [
            'symptoms', 'error_signature', 'error_signatures', 'root_cause',
            'root_cause_category', 'impact', 'tags'
        ]),
        'resolution': _extract_claims(record, record_id, [
            'resolution_steps', 'actions', 'workaround', 'fix_version'
        ]),
        'playbook': _extract_claims(record, record_id, [
            'purpose', 'category', 'prerequisites', 'diagnostic_steps',
            'verification_steps', 'risk_level', 'estimated_duration', 'escalation_path'
        ]),
        'links': _extract_claims(record, record_id, [
            'affected_cases', 'applicable_cases', 'linked_bugs', 'linked_playbooks', 'related_cases'
        ]),
    }


def _extract_claims(record, record_id, fields):
    claims = []
    for field in fields:
        value = record.get(field)
        if value is None:
            continue
        if isinstance(value, list):
            for v in value:
                if v:
                    claims.append({'record_id': record_id, 'field': field, 'text': str(v)})
        else:
            if value:
                claims.append({'record_id': record_id, 'field': field, 'text': str(value)})
    return claims
