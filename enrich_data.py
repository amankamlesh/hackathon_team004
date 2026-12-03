#!/usr/bin/env python3
"""
Data enrichment script to add owner and assigned_team fields to all records
in cases.json, bugs.json, and playbooks.json based on component mapping.
"""

import json
from pathlib import Path

# Component to team/owner mapping
COMPONENT_TEAM_MAP = {
    "gateway": {
        "team": "Gateway Reliability",
        "owner": "Gateway Incident Lead"
    },
    "auth": {
        "team": "Auth Platform Team",
        "owner": "Auth Platform Lead"
    },
    "storage": {
        "team": "Storage Engineering",
        "owner": "Storage Engineering Lead"
    },
    "notification": {
        "team": "Notification Services",
        "owner": "Notification Services Lead"
    },
    "billing": {
        "team": "Billing Platform",
        "owner": "Billing Platform Lead"
    },
    "export": {
        "team": "Export Services",
        "owner": "Export Services Lead"
    },
    "batch_worker": {
        "team": "Batch Processing Team",
        "owner": "Batch Processing Lead"
    },
    "api_gateway": {
        "team": "API Gateway Team",
        "owner": "API Gateway Lead"
    }
}

def get_team_and_owner(component: str) -> tuple:
    """Get team and owner for a component."""
    mapping = COMPONENT_TEAM_MAP.get(component, {
        "team": "Platform Engineering",
        "owner": "Platform Engineering Lead"
    })
    return mapping["team"], mapping["owner"]

def enrich_cases(input_path: Path, output_path: Path):
    """Add owner and assigned_team to all cases."""
    with open(input_path, 'r') as f:
        cases = json.load(f)

    for case in cases:
        component = case.get("component", "")
        team, owner = get_team_and_owner(component)
        case["assigned_team"] = team
        case["owner"] = owner

    with open(output_path, 'w') as f:
        json.dump(cases, f, indent=2)

    print(f"Enriched {len(cases)} cases -> {output_path}")

def enrich_bugs(input_path: Path, output_path: Path):
    """Add owner and assigned_team to all bugs."""
    with open(input_path, 'r') as f:
        bugs = json.load(f)

    for bug in bugs:
        component = bug.get("component", "")
        team, owner = get_team_and_owner(component)
        bug["assigned_team"] = team
        bug["owner"] = owner

    with open(output_path, 'w') as f:
        json.dump(bugs, f, indent=2)

    print(f"Enriched {len(bugs)} bugs -> {output_path}")

def enrich_playbooks(input_path: Path, output_path: Path):
    """Add owner and assigned_team to all playbooks."""
    with open(input_path, 'r') as f:
        playbooks = json.load(f)

    for pb in playbooks:
        component = pb.get("component", "")
        team, owner = get_team_and_owner(component)
        pb["assigned_team"] = team
        pb["owner"] = owner

    with open(output_path, 'w') as f:
        json.dump(playbooks, f, indent=2)

    print(f"Enriched {len(playbooks)} playbooks -> {output_path}")

if __name__ == "__main__":
    base = Path(__file__).parent / "data"

    enrich_cases(base / "cases.json", base / "cases.json")
    enrich_bugs(base / "bugs.json", base / "bugs.json")
    enrich_playbooks(base / "playbooks.json", base / "playbooks.json")

    print("\nAll files enriched successfully!")