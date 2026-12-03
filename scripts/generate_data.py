# Synthetic Data Generator - Generates 100 realistic support cases, bugs, and playbooks
#
# The generator ALWAYS emits the five canonical demo/scenario records first
# (CASE-8934, CASE-9055, BUG-3312, PB-109, PB-515) so the acceptance tests and
# the Streamlit demo scenarios work, then fills up with bulk synthetic records.

import json
import os
import random
from datetime import datetime, timedelta

# Seed for reproducibility
random.seed(42)

TODAY = datetime(2026, 12, 3)

COMPONENTS = ["gateway", "auth", "storage", "batch_worker", "export", "billing", "api_gateway", "notification"]
VERSIONS = ["v4.0", "v4.1", "v4.2", "v4.3", "v4.4", "v5.0"]
SEVERITIES = ["S1", "S2", "S3", "S4"]
STATUSES_CASE = ["resolved", "resolved", "resolved", "open", "in_progress"]
STATUSES_BUG = ["closed", "fix_in_progress", "open", "resolved", "under_investigation"]
VERIFICATIONS = ["confirmed", "approved", "verified", "draft", "unverified"]

SYMPTOMS_TEMPLATE = [
    ("gateway", "batch sync stalls at {pct}% with timeout warning", "Thread-pool exhaustion in {comp} serializer", "Increase {comp} thread pool size and apply timeout mitigation"),
    ("auth", "OAuth token refresh failure after recent update", "Session token revocation race condition", "Regenerate OAuth certificates and update token refresh config"),
    ("storage", "data corruption during large file export", "File handle leak in export module under concurrent access", "Add context manager to export writer and increase file handle limit"),
    ("billing", "payment webhook delivery timeout on retry", "HTTP client connection pool exhaustion in webhook dispatcher", "Increase webhook timeout and implement exponential backoff"),
    ("api_gateway", "rate limiter blocking valid traffic after deployment", "Redis cluster connection timeout in token bucket filter", "Restart Redis cluster nodes and adjust rate limit window"),
    ("notification", "email queue backlog growing without processing", "Worker thread deadlock in SMTP socket pool", "Restart notification worker pool and update SMTP connection timeout"),
    ("gateway", "intermittent connection reset during high load", "Async worker connection leak under sustained traffic", "Apply connection leak fix and restart gateway ingress nodes"),
    ("auth", "JWT signature validation failure on regional nodes", "Clock skew between auth validator and identity provider", "Synchronize NTP clocks across regional auth nodes"),
]


def _days_ago(n: int) -> str:
    return (TODAY - timedelta(days=n)).strftime("%Y-%m-%d")


def generate_synthetic_data():
    cases = []
    bugs = []
    playbooks = []

    # ------------------------------------------------------------------ #
    # CANONICAL RECORDS — referenced by tests/run_tests.py and the demo
    # scenarios in app/main.py. These must always exist.
    # ------------------------------------------------------------------ #
    cases.append({
        "case_id": "CASE-8934",
        "status": "resolved",
        "severity": "S2",
        "product_version": "v4.2",
        "component": "gateway",
        "symptoms": "Nightly batch sync stalls at 80% with a timeout warning after "
                    "upgrading gateway nodes; CPU and memory look normal.",
        "error_signature": "thread pool exhaustion in gateway batch serializer",
        "root_cause": "Gateway serializer thread pool too small for v4.2 batch loads; "
                      "upgrade changed default concurrency",
        "resolution_steps": [
            "Increase gateway serializer thread pool_size to 32",
            "Apply timeout mitigation config (batch_timeout=600s)",
            "Rolling restart of gateway nodes",
        ],
        "match_keywords": ["gateway", "v4.2", "batch", "sync", "stall", "timeout",
                           "thread pool", "serializer"],
        "verification_status": "confirmed",
        "created_date": _days_ago(45),
    })
    cases.append({
        "case_id": "CASE-9055",
        "status": "open",
        "severity": "S1",
        "product_version": "v4.3",
        "component": "gateway",
        "symptoms": "Intermittent sync failures with connection reset on gateway "
                    "nodes under sustained traffic.",
        "error_signature": "async worker connection leak under sustained traffic",
        "root_cause": "under investigation — suspected async worker connection leak",
        "resolution_steps": [
            "Collect gateway ingress connection logs",
            "Capture netstat snapshots during failure window",
        ],
        "match_keywords": ["gateway", "v4.3", "sync", "failure", "connection reset",
                           "intermittent", "worker"],
        "verification_status": "active",
        "created_date": _days_ago(3),
    })

    bugs.append({
        "bug_id": "BUG-3312",
        "status": "closed",
        "product_version": "v4.2",
        "component": "gateway",
        "symptoms": "Batch sync stalls at 80% with timeout warning on gateway nodes "
                    "running v4.2.",
        "error_signature": "thread pool exhaustion in gateway batch serializer",
        "root_cause": "Fixed: gateway batch serializer thread-pool exhaustion in v4.2 "
                      "caused batch sync stall at 80%",
        "resolution_steps": [
            "Upgrade to v4.2.1 or apply hotfix HF-2211",
            "Increase serializer thread pool_size to 32 as an interim workaround",
            "Set batch_timeout=600s until upgrade",
        ],
        "match_keywords": ["gateway", "v4.2", "batch", "sync", "stall", "timeout",
                           "thread pool", "exhaustion", "serializer", "hotfix"],
        "verification_status": "confirmed",
        "affected_cases": ["CASE-8934"],
        "created_date": _days_ago(60),
    })

    playbooks.append({
        "playbook_id": "PB-109",
        "status": "approved",
        "product_version": "v4.2",
        "component": "gateway",
        "title": "Gateway v4.2 batch sync stall / timeout mitigation",
        "summary": "Mitigation runbook for batch sync stalls on gateway v4.2: "
                   "thread pool sizing and timeout configuration.",
        "actions": [
            "Confirm symptom: batch sync stall percentage and timeout warning in logs",
            "Increase gateway serializer thread pool_size to 32",
            "Set batch_timeout=600s in gateway config",
            "Rolling restart gateway nodes and verify sync completion",
        ],
        "match_keywords": ["gateway", "v4.2", "batch", "sync", "stall", "timeout",
                           "thread pool", "pool_size", "mitigation"],
        "verification_status": "approved",
        "applicable_cases": ["CASE-8934"],
        "created_date": _days_ago(50),
    })
    playbooks.append({
        "playbook_id": "PB-515",
        "status": "approved",
        "product_version": "v5.0",
        "component": "storage",
        "title": "Novel storage anomaly — diagnostic data collection",
        "summary": "First-response diagnostic runbook for unexplained storage "
                   "behavior on v5.0: data collection before escalation.",
        "actions": [
            "Capture storage service logs for the failure window",
            "Record memory profiles and heap dumps",
            "Collect environment details (version, config, recent changes)",
            "Escalate to engineering with collected diagnostics",
        ],
        "match_keywords": ["storage", "v5.0", "anomaly", "diagnostic", "memory",
                           "leak", "escalation", "data collection"],
        "verification_status": "approved",
        "applicable_cases": [],
        "created_date": _days_ago(20),
    })

    # ------------------------------------------------------------------ #
    # BULK SYNTHETIC RECORDS — 100 cases, 100 bugs, 30 playbooks
    # ------------------------------------------------------------------ #
    # Generate 100 Cases
    for i in range(1, 101):
        case_id = f"CASE-{9100 + i}"
        comp = random.choice(COMPONENTS)
        ver = random.choice(VERSIONS)
        sev = random.choice(SEVERITIES)
        status = random.choice(STATUSES_CASE)

        # Pick a symptom template or generate one
        template = random.choice(SYMPTOMS_TEMPLATE)
        symptom_text = template[1].format(pct=random.choice([70, 80, 85, 90, 95]), comp=comp)
        error_sig = template[2].format(comp=comp)
        root_cause = f"Underlying {comp} failure mode in {ver}"
        steps = [
            f"Review {comp} diagnostic logs for error signatures",
            f"Apply configuration workaround for {ver}",
            f"Monitor metrics and verify resolution",
        ]

        days_ago = random.randint(1, 500)

        case = {
            "case_id": case_id,
            "status": "open" if status in ("open", "in_progress") else "resolved",
            "severity": sev,
            "product_version": ver,
            "component": comp,
            "symptoms": symptom_text,
            "error_signature": error_sig,
            "root_cause": root_cause,
            "resolution_steps": steps,
            "match_keywords": [comp, ver, "timeout", "sync", "failure", "error", "batch"],
            "verification_status": "confirmed" if status == "resolved" else "active",
            "created_date": _days_ago(days_ago),
        }
        cases.append(case)

    # Generate 100 Bugs
    for i in range(1, 101):
        bug_id = f"BUG-{3400 + i}"
        comp = random.choice(COMPONENTS)
        ver = random.choice(VERSIONS)
        status = random.choice(STATUSES_BUG)

        template = random.choice(SYMPTOMS_TEMPLATE)
        symptom_text = template[2].format(comp=comp)
        root_cause = f"Code defect in {comp} module for {ver}"
        steps = [
            f"Patch {comp} service in {ver} release",
            f"Apply hotfix configuration workaround",
            f"Verify stability under load test",
        ]

        days_ago = random.randint(1, 400)

        bug = {
            "bug_id": bug_id,
            "status": status,
            "product_version": ver,
            "component": comp,
            "symptoms": symptom_text,
            "error_signature": f"ERR-{comp.upper()}-{random.randint(1000, 9999)}",
            "root_cause": root_cause,
            "resolution_steps": steps,
            "match_keywords": [comp, ver, "bug", "defect", "exhaustion", "failure"],
            "verification_status": random.choice(VERIFICATIONS),
            "affected_cases": [f"CASE-{random.randint(9101, 9200)}"],
            "created_date": _days_ago(days_ago),
        }
        bugs.append(bug)

    # Generate 30 Playbooks
    for i in range(1, 31):
        pb_id = f"PB-{200 + i}"
        comp = random.choice(COMPONENTS)
        ver = random.choice(VERSIONS)

        pb = {
            "playbook_id": pb_id,
            "status": "approved",
            "product_version": ver,
            "component": comp,
            "title": f"Troubleshooting and Mitigation for {comp.title()} in {ver}",
            "summary": f"Standard operating procedure for resolving {comp} anomalies on {ver}",
            "actions": [
                f"Check {comp} log files for error traces",
                f"Adjust timeout and thread pool configuration for {ver}",
                f"Verify service recovery and monitor metrics",
            ],
            "match_keywords": [comp, ver, "playbook", "mitigation", "troubleshooting", "runbook"],
            "verification_status": "approved",
            "applicable_cases": [],
            "created_date": _days_ago(200),
        }
        playbooks.append(pb)

    data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
    os.makedirs(data_dir, exist_ok=True)

    with open(os.path.join(data_dir, 'cases.json'), 'w', encoding='utf-8') as f:
        json.dump(cases, f, indent=2)

    with open(os.path.join(data_dir, 'bugs.json'), 'w', encoding='utf-8') as f:
        json.dump(bugs, f, indent=2)

    with open(os.path.join(data_dir, 'playbooks.json'), 'w', encoding='utf-8') as f:
        json.dump(playbooks, f, indent=2)

    print(f"Successfully generated {len(cases)} cases, {len(bugs)} bugs, and {len(playbooks)} playbooks in {data_dir}")


if __name__ == "__main__":
    generate_synthetic_data()
