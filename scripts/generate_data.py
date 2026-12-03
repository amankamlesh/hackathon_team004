# Synthetic Data Generator - Generates comprehensive support cases, bugs, and playbooks
#
# The generator ALWAYS emits the five canonical demo/scenario records first
# (CASE-8934, CASE-9055, BUG-3312, PB-109, PB-515) so the acceptance tests and
# the Streamlit demo scenarios work, then fills up with bulk synthetic records.

import json
import os
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any

# Seed for reproducibility
random.seed(42)

TODAY = datetime(2026, 12, 3)

# Extended components with sub-components
COMPONENTS = [
    "gateway", "auth", "storage", "batch_worker", "export",
    "billing", "api_gateway", "notification", "monitoring",
    "search", "analytics", "workflow", "ingestion", "sync"
]

# Extended versions
VERSIONS = ["v4.0", "v4.1", "v4.2", "v4.3", "v4.4", "v5.0", "v5.1", "v5.2"]

SEVERITIES = ["S1", "S2", "S3", "S4"]
STATUSES_CASE = ["resolved", "resolved", "resolved", "open", "in_progress", "escalated", "on_hold"]
STATUSES_BUG = ["closed", "fix_in_progress", "open", "resolved", "under_investigation", "wont_fix", "duplicate"]
VERIFICATIONS = ["confirmed", "approved", "verified", "draft", "unverified", "rejected"]

# Teams and owners
TEAMS = [
    "Gateway Support", "Identity Support", "Storage Support", "Batch Support",
    "Export Support", "Billing Support", "API Support", "Notification Support",
    "Platform Engineering", "SRE Team", "Security Team", "Data Engineering"
]

OWNERS = [
    "alex.chen", "sarah.jones", "mike.rodriguez", "emily.wang", "david.kim",
    "lisa.patel", "james.taylor", "maria.garcia", "robert.chen", "amanda.foster",
    "chris.nguyen", "jennifer.lee", "daniel.brown", "michelle.davis", "kevin.wilson"
]

CUSTOMERS = [
    "Acme Corp", "Globex Inc", "Initech", "Umbrella Corp", "Wayne Enterprises",
    "Stark Industries", "Cyberdyne Systems", "Oscorp", "Massive Dynamic", "LexCorp",
    "Weyland-Yutani", "Tyrell Corp", "Soylent Corp", "Aperture Science", "Black Mesa",
    "Contoso Ltd", "Northwind Traders", "Adventure Works", "Fabrikam", "Tailspin Toys"
]

ENVIRONMENTS = ["production", "staging", "development", "dr", "canary"]
DEPLOYMENT_TYPES = ["kubernetes", "vm", "bare_metal", "serverless", "hybrid"]

# Rich symptom templates with detailed context
SYMPTOMS_TEMPLATE = [
    {
        "component": "gateway",
        "symptom": "batch sync stalls at {pct}% with timeout warning after {action}",
        "error": "Thread-pool exhaustion in {comp} serializer under {load} load",
        "root_cause": "Gateway serializer thread pool too small for {ver} batch loads; {action} changed default concurrency",
        "resolution": [
            "Increase {comp} serializer thread pool_size to {pool_size}",
            "Apply timeout mitigation config (batch_timeout={timeout}s)",
            "Rolling restart of {comp} nodes",
            "Monitor sync completion metrics for 24h"
        ],
        "keywords": ["gateway", "batch", "sync", "stall", "timeout", "thread pool", "serializer", "concurrency"]
    },
    {
        "component": "auth",
        "symptom": "OAuth token refresh failure after {action}",
        "error": "Session token revocation race condition in {comp} validator",
        "root_cause": "OAuth certificate rotation in {ver} introduced timing window for token revocation",
        "resolution": [
            "Regenerate OAuth certificates with {key_size}-bit keys",
            "Update token refresh config with increased clock_skew_tolerance",
            "Deploy hotfix HF-{hotfix_num} to {comp} service",
            "Verify token refresh success rate > 99.9%"
        ],
        "keywords": ["auth", "oauth", "token", "refresh", "failure", "certificate", "race condition", "revocation"]
    },
    {
        "component": "storage",
        "symptom": "data corruption during large file {operation} on {env} environment",
        "error": "File handle leak in {comp} module under concurrent {operation} access",
        "root_cause": "Missing context manager in export writer causes handle exhaustion at scale",
        "resolution": [
            "Add context manager to {comp} writer with proper cleanup",
            "Increase file handle limit (ulimit -n {ulimit}) on {comp} nodes",
            "Implement connection pooling for {comp} database connections",
            "Add integrity checksums for {operation} verification"
        ],
        "keywords": ["storage", "data corruption", "file handle", "leak", "concurrent", "export", "checksum"]
    },
    {
        "component": "billing",
        "symptom": "payment webhook delivery timeout on retry for {customer}",
        "error": "HTTP client connection pool exhaustion in webhook dispatcher",
        "root_cause": "Webhook dispatcher uses fixed pool size; traffic spike from {customer} exceeds capacity",
        "resolution": [
            "Increase webhook timeout from {old_timeout}s to {new_timeout}s",
            "Implement exponential backoff with jitter (base={base}s, max={max}s)",
            "Scale webhook dispatcher horizontally to {replicas} replicas",
            "Add circuit breaker for failing webhook endpoints"
        ],
        "keywords": ["billing", "payment", "webhook", "timeout", "retry", "connection pool", "exponential backoff", "circuit breaker"]
    },
    {
        "component": "api_gateway",
        "symptom": "rate limiter blocking valid traffic after {action}",
        "error": "Redis cluster connection timeout in token bucket filter",
        "root_cause": "Redis cluster failover in {ver} caused temporary connection disruption to rate limiter",
        "resolution": [
            "Restart Redis cluster nodes in {region} region",
            "Adjust rate limit window from {old_window}s to {new_window}s",
            "Increase Redis client timeout to {timeout}ms",
            "Add local in-memory fallback for rate limiting"
        ],
        "keywords": ["api_gateway", "rate limiter", "redis", "token bucket", "connection timeout", "failover"]
    },
    {
        "component": "notification",
        "symptom": "email queue backlog growing without processing on {env}",
        "error": "Worker thread deadlock in SMTP socket pool under {load} load",
        "root_cause": "SMTP connection pool exhaustion causes worker deadlock when all threads wait for sockets",
        "resolution": [
            "Restart notification worker pool gracefully",
            "Update SMTP connection timeout to {timeout}s",
            "Increase SMTP pool size to {pool_size}",
            "Add deadlock detection and automatic recovery"
        ],
        "keywords": ["notification", "email", "queue", "backlog", "smtp", "deadlock", "worker", "socket pool"]
    },
    {
        "component": "gateway",
        "symptom": "intermittent connection reset during high load on {env}",
        "error": "Async worker connection leak under sustained traffic",
        "root_cause": "Async worker fails to return connections to pool on exception path",
        "resolution": [
            "Apply connection leak fix in {comp} worker (PR-#{pr_num})",
            "Restart {comp} ingress nodes in {region}",
            "Add connection pool monitoring alerts",
            "Implement connection health checks every {interval}s"
        ],
        "keywords": ["gateway", "connection reset", "async", "worker", "leak", "sustained traffic", "ingress"]
    },
    {
        "component": "auth",
        "symptom": "JWT signature validation failure on regional nodes in {region}",
        "error": "Clock skew between {comp} validator and identity provider",
        "root_cause": "NTP synchronization failure on {region} regional auth nodes",
        "resolution": [
            "Synchronize NTP clocks across regional {comp} nodes",
            "Increase JWT clock skew tolerance to {tolerance}s",
            "Add clock drift monitoring alert",
            "Deploy time sync validation to {comp} startup"
        ],
        "keywords": ["auth", "jwt", "signature", "validation", "clock skew", "ntp", "regional", "identity provider"]
    },
    {
        "component": "batch_worker",
        "symptom": "batch job {job_name} fails with OOM on {env}",
        "error": "Memory leak in {comp} processor when handling {data_type} records",
        "root_cause": "Accumulator pattern in {comp} processor retains references to processed records",
        "resolution": [
            "Fix memory leak by clearing accumulator after each batch",
            "Increase {comp} pod memory limit to {memory}Gi",
            "Add memory profiling to CI pipeline",
            "Implement batch streaming instead of full accumulation"
        ],
        "keywords": ["batch_worker", "oom", "memory leak", "accumulator", "batch", "processor", "streaming"]
    },
    {
        "component": "export",
        "symptom": "export job hangs at {pct}% for {customer} dataset",
        "error": "Deadlock in {comp} writer when multiple exporters target same destination",
        "root_cause": "Export writer acquires locks in different order for parallel exports",
        "resolution": [
            "Standardize lock acquisition order in {comp} writer",
            "Add export queue with single-writer guarantee",
            "Implement export progress checkpoints",
            "Add timeout and automatic cancellation for stuck exports"
        ],
        "keywords": ["export", "hang", "deadlock", "writer", "parallel", "lock", "checkpoint", "queue"]
    },
    {
        "component": "monitoring",
        "symptom": "metrics pipeline latency spike to {latency}s on {env}",
        "error": "Backpressure in {comp} ingest pipeline during {event}",
        "root_cause": "Metrics buffer overflow when {event} generates {volume}x normal volume",
        "resolution": [
            "Increase {comp} buffer size to {buffer_size}MB",
            "Add backpressure handling with adaptive sampling",
            "Scale {comp} ingest horizontally to {replicas} replicas",
            "Implement priority queue for critical metrics"
        ],
        "keywords": ["monitoring", "metrics", "latency", "backpressure", "buffer", "ingest", "sampling", "priority"]
    },
    {
        "component": "search",
        "symptom": "search query timeout for complex queries on {ver}",
        "error": "Query planner chooses suboptimal plan for {query_type} queries",
        "root_cause": "Missing index on {field} column causes full table scan for {query_type}",
        "resolution": [
            "Add composite index on ({index_fields}) for {query_type}",
            "Update query planner statistics with ANALYZE",
            "Implement query timeout of {timeout}s",
            "Add query plan cache for frequent patterns"
        ],
        "keywords": ["search", "timeout", "query planner", "index", "full table scan", "analyze", "cache"]
    },
    {
        "component": "analytics",
        "symptom": "analytics dashboard shows stale data for {customer}",
        "error": "ETL pipeline {pipeline_name} stuck in {stage} stage",
        "root_cause": "Partition pruning failure in {comp} warehouse causes full partition scan",
        "resolution": [
            "Refresh partition statistics for {comp} warehouse",
            "Add partition pruning validation to ETL tests",
            "Restart stuck ETL pipeline {pipeline_name}",
            "Implement data freshness SLA alert"
        ],
        "keywords": ["analytics", "stale data", "etl", "pipeline", "partition", "pruning", "warehouse", "freshness"]
    },
    {
        "component": "workflow",
        "symptom": "workflow {workflow_name} stuck in {state} state",
        "error": "State machine transition timeout in {comp} engine",
        "root_cause": "External service {service} callback not received within timeout",
        "resolution": [
            "Increase {comp} callback timeout to {timeout}s",
            "Add workflow recovery for {state} state",
            "Implement idempotent callback handling for {service}",
            "Add workflow state monitoring dashboard"
        ],
        "keywords": ["workflow", "stuck", "state machine", "transition", "callback", "timeout", "recovery", "idempotent"]
    },
    {
        "component": "ingestion",
        "symptom": "data ingestion pipeline drops {pct}% of events from {source}",
        "error": "Schema validation failure in {comp} validator for {event_type} events",
        "root_cause": "Schema evolution in {source} producer not propagated to {comp} validator",
        "resolution": [
            "Update {comp} validator schema to v{schema_version}",
            "Add schema compatibility check to CI/CD",
            "Reprocess dropped events from {source} DLQ",
            "Implement schema registry with versioning"
        ],
        "keywords": ["ingestion", "drop", "schema", "validation", "evolution", "dlq", "reprocess", "registry"]
    },
    {
        "component": "sync",
        "symptom": "cross-region sync replication lag exceeds {lag}s",
        "error": "Network partition between {region1} and {region2} affects {comp}",
        "root_cause": "Inter-region link saturation during {event} causes replication backlog",
        "resolution": [
            "Increase {comp} replication bandwidth allocation",
            "Enable compression for cross-region sync traffic",
            "Add sync lag alerting with {threshold}s threshold",
            "Implement priority sync for critical datasets"
        ],
        "keywords": ["sync", "replication", "lag", "cross-region", "network partition", "bandwidth", "compression", "priority"]
    },
]


def _days_ago(n: int) -> str:
    return (TODAY - timedelta(days=n)).strftime("%Y-%m-%d")


def _random_date_within(days_back: int) -> str:
    return _days_ago(random.randint(1, days_back))


def _generate_case_id(base: int, index: int) -> str:
    return f"CASE-{base + index}"


def _generate_bug_id(base: int, index: int) -> str:
    return f"BUG-{base + index}"


def _generate_playbook_id(base: int, index: int) -> str:
    return f"PB-{base + index}"


def _generate_sla_deadline(severity: str, created_date: str) -> str:
    """Generate SLA deadline based on severity."""
    created = datetime.strptime(created_date, "%Y-%m-%d")
    sla_hours = {"S1": 4, "S2": 8, "S3": 24, "S4": 72}
    deadline = created + timedelta(hours=sla_hours.get(severity, 24))
    return deadline.strftime("%Y-%m-%d %H:%M:%S")


def _generate_resolution_steps(template: Dict, comp: str, ver: str) -> List[str]:
    """Generate resolution steps with variable substitution."""
    steps = []
    for step in template["resolution"]:
        step = step.format(
            comp=comp,
            ver=ver,
            pool_size=random.choice([16, 32, 64, 128]),
            timeout=random.choice([300, 600, 900, 1200]),
            key_size=random.choice([2048, 4096]),
            hotfix_num=random.randint(1000, 9999),
            ulimit=random.choice([65536, 131072, 262144]),
            operation=random.choice(["export", "import", "sync", "backup"]),
            old_timeout=random.choice([30, 60]),
            new_timeout=random.choice([120, 180, 300]),
            base=random.choice([1, 2, 5]),
            max=random.choice([60, 120, 300]),
            replicas=random.choice([3, 5, 7, 10]),
            region=random.choice(["us-east-1", "us-west-2", "eu-west-1", "ap-southeast-1"]),
            old_window=random.choice([60, 120]),
            new_window=random.choice([300, 600]),
            pr_num=random.randint(1000, 9999),
            interval=random.choice([30, 60, 120]),
            tolerance=random.choice([30, 60, 120]),
            job_name=random.choice(["daily_agg", "monthly_rollup", "hourly_sync", "realtime_process"]),
            data_type=random.choice(["json", "parquet", "avro", "protobuf"]),
            memory=random.choice([4, 8, 16, 32]),
            pct=random.choice([70, 80, 85, 90, 95]),
            customer=random.choice(CUSTOMERS),
            latency=random.choice([5, 10, 30, 60]),
            event=random.choice(["black_friday", "product_launch", "marketing_campaign", "quarterly_close"]),
            volume=random.choice([10, 50, 100, 500]),
            buffer_size=random.choice([256, 512, 1024, 2048]),
            query_type=random.choice(["fuzzy", "wildcard", "regex", "geo"]),
            field=random.choice(["created_at", "updated_at", "customer_id", "session_id"]),
            query_timeout=random.choice([30, 60, 120]),
            index_fields=random.choice(["(customer_id, created_at)", "(session_id, event_type)", "(tenant_id, timestamp)"]),
            pipeline_name=random.choice(["daily_rollup", "hourly_agg", "realtime_stream", "weekly_summary"]),
            stage=random.choice(["extract", "transform", "load", "validate"]),
            workflow_name=random.choice(["order_processing", "user_onboarding", "billing_cycle", "report_generation"]),
            state=random.choice(["pending_approval", "waiting_external", "retry", "compensating"]),
            service=random.choice(["payment_gateway", "email_service", "sms_provider", "inventory_api"]),
            source=random.choice(["kafka", "kinesis", "pubsub", "eventhub"]),
            event_type=random.choice(["page_view", "purchase", "signup", "error"]),
            schema_version=random.randint(1, 10),
            region1=random.choice(["us-east-1", "us-west-2", "eu-west-1"]),
            region2=random.choice(["us-west-2", "eu-west-1", "ap-southeast-1"]),
            lag=random.choice([300, 600, 1800, 3600]),
            threshold=random.choice([120, 300, 600]),
        )
        steps.append(step)
    return steps


def _generate_match_keywords(template: Dict, comp: str, ver: str) -> List[str]:
    """Generate match keywords with variable substitution."""
    base_keywords = template["keywords"].copy()
    base_keywords.extend([comp, ver])
    # Add some additional context keywords
    additional = [
        random.choice(ENVIRONMENTS),
        random.choice(DEPLOYMENT_TYPES),
        random.choice(["production", "incident", "outage", "degradation", "regression"]),
        random.choice(["morning", "evening", "weekend", "holiday", "peak_hours"]),
    ]
    base_keywords.extend(additional)
    return list(set(base_keywords))  # Deduplicate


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
        # Extended fields
        "owner": "alex.chen",
        "assigned_team": "Gateway Support",
        "customer": "Acme Corp",
        "environment": "production",
        "deployment_type": "kubernetes",
        "sla_deadline": "2026-10-19 16:00:00",
        "resolved_date": "2026-10-19 14:30:00",
        "resolution_time_hours": 2.5,
        "linked_bugs": ["BUG-3312"],
        "linked_playbooks": ["PB-109"],
        "tags": ["regression", "upgrade", "performance"],
        "impact": "Batch processing delayed by 4 hours, affecting 500+ customers",
        "root_cause_category": "configuration",
        "prevention_steps": [
            "Add thread pool sizing to upgrade checklist",
            "Implement pre-upgrade load testing",
            "Add automated concurrency validation"
        ],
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
        # Extended fields
        "owner": "sarah.jones",
        "assigned_team": "Gateway Support",
        "customer": "Globex Inc",
        "environment": "production",
        "deployment_type": "kubernetes",
        "sla_deadline": _generate_sla_deadline("S1", _days_ago(3)),
        "resolved_date": None,
        "resolution_time_hours": None,
        "linked_bugs": ["BUG-3501"],
        "linked_playbooks": [],
        "tags": ["intermittent", "connection_leak", "high_priority"],
        "impact": "5% sync failure rate during peak hours, affecting 1000+ customers",
        "root_cause_category": "unknown",
        "prevention_steps": [],
    })

    # Add more canonical cases for better coverage
    cases.append({
        "case_id": "CASE-9100",
        "status": "resolved",
        "severity": "S1",
        "product_version": "v5.0",
        "component": "storage",
        "symptoms": "Complete storage outage on v5.0 cluster - all read/write operations failing with timeout",
        "error_signature": "storage node leader election failure causing split-brain",
        "root_cause": "Network partition between availability zones triggered incorrect leader election",
        "resolution_steps": [
            "Force manual leader election on primary zone",
            "Restore network connectivity between zones",
            "Verify data consistency across replicas",
            "Implement improved partition detection"
        ],
        "match_keywords": ["storage", "v5.0", "outage", "leader election", "split-brain", "network partition"],
        "verification_status": "confirmed",
        "created_date": _days_ago(10),
        "owner": "mike.rodriguez",
        "assigned_team": "Storage Support",
        "customer": "Stark Industries",
        "environment": "production",
        "deployment_type": "kubernetes",
        "sla_deadline": "2026-11-23 08:00:00",
        "resolved_date": "2026-11-23 06:45:00",
        "resolution_time_hours": 1.25,
        "linked_bugs": ["BUG-3450"],
        "linked_playbooks": ["PB-515"],
        "tags": ["outage", "data_consistency", "critical"],
        "impact": "Complete storage unavailability for 45 minutes, affecting all v5.0 customers",
        "root_cause_category": "network",
        "prevention_steps": [
            "Add multi-zone quorum requirements",
            "Implement automated partition detection",
            "Add storage health dashboard"
        ],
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
        # Extended fields
        "owner": "alex.chen",
        "assigned_team": "Platform Engineering",
        "fix_version": "v4.2.1",
        "fix_date": "2026-10-15",
        "regression_risk": "low",
        "test_coverage": "added_thread_pool_test",
        "related_bugs": [],
        "cve": None,
        "severity": "S2",
        "priority": "P1",
        "labels": ["regression", "performance", "thread_pool"],
    })

    bugs.append({
        "bug_id": "BUG-3501",
        "status": "fix_in_progress",
        "product_version": "v4.3",
        "component": "gateway",
        "symptoms": "Gateway connection reset and intermittent sync failures under sustained traffic",
        "error_signature": "async worker connection leak under sustained traffic",
        "root_cause": "under investigation - suspected async worker connection leak",
        "resolution_steps": [
            "Collect gateway ingress connection logs",
            "Capture netstat snapshots during the failure window",
            "Patch the async worker connection lifecycle"
        ],
        "match_keywords": ["gateway", "v4.3", "sync", "connection reset",
                           "intermittent", "worker", "leak", "async"],
        "verification_status": "active",
        "affected_cases": ["CASE-9055"],
        "created_date": _days_ago(15),
        # Extended fields
        "owner": "sarah.jones",
        "assigned_team": "Platform Engineering",
        "fix_version": "v4.3.1",
        "fix_date": None,
        "regression_risk": "medium",
        "test_coverage": "connection_leak_detection",
        "related_bugs": [],
        "cve": None,
        "severity": "S1",
        "priority": "P0",
        "labels": ["connection_leak", "async", "high_priority"],
    })

    # Add more canonical bugs
    bugs.append({
        "bug_id": "BUG-3450",
        "status": "closed",
        "product_version": "v5.0",
        "component": "storage",
        "symptoms": "Storage node leader election failure causing split-brain scenario",
        "error_signature": "raft leader election timeout during network partition",
        "root_cause": "Raft election timeout too aggressive for cross-AZ latency; network partition triggered dual leadership",
        "resolution_steps": [
            "Increase raft election timeout from 150ms to 500ms for cross-AZ deployments",
            "Add pre-vote protocol to prevent disruptive elections",
            "Implement network partition detection with automatic read-only mode",
            "Deploy fix in v5.0.1"
        ],
        "match_keywords": ["storage", "v5.0", "raft", "leader election", "split-brain", "network partition", "cross-az"],
        "verification_status": "confirmed",
        "affected_cases": ["CASE-9100"],
        "created_date": _days_ago(20),
        "owner": "mike.rodriguez",
        "assigned_team": "Platform Engineering",
        "fix_version": "v5.0.1",
        "fix_date": "2026-11-20",
        "regression_risk": "low",
        "test_coverage": "raft_election_timeout_test, partition_detection_test",
        "related_bugs": [],
        "cve": "CVE-2026-XXXX",
        "severity": "S1",
        "priority": "P0",
        "labels": ["data_consistency", "raft", "critical", "security"],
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
        # Extended fields
        "author": "alex.chen",
        "reviewer": "sarah.jones",
        "approval_date": "2026-10-14",
        "purpose": "mitigation",
        "category": "performance",
        "estimated_time_minutes": 30,
        "required_access": ["gateway_admin", "config_management"],
        "rollback_steps": [
            "Revert thread pool_size to default (16)",
            "Revert batch_timeout to default (300s)",
            "Rolling restart gateway nodes"
        ],
        "success_criteria": [
            "Batch sync completes within expected time window",
            "No timeout warnings in gateway logs",
            "CPU/memory within normal ranges"
        ],
        "related_playbooks": ["PB-110", "PB-115"],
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
        # Extended fields
        "author": "mike.rodriguez",
        "reviewer": "emily.wang",
        "approval_date": "2026-11-13",
        "purpose": "diagnostic",
        "category": "investigation",
        "estimated_time_minutes": 60,
        "required_access": ["storage_admin", "logs_access", "profiling_tools"],
        "rollback_steps": [],
        "success_criteria": [
            "Diagnostic bundle collected",
            "Engineering team has sufficient data for root cause analysis"
        ],
        "related_playbooks": ["PB-516", "PB-520"],
    })

    # ------------------------------------------------------------------ #
    # BULK SYNTHETIC RECORDS — 500 cases, 500 bugs, 200 playbooks
    # ------------------------------------------------------------------ #

    # Generate 500 Cases
    for i in range(1, 501):
        case_id = f"CASE-{9100 + i}"
        template = random.choice(SYMPTOMS_TEMPLATE)
        comp = template["component"]
        ver = random.choice(VERSIONS)
        sev = random.choice(SEVERITIES)
        status = random.choice(STATUSES_CASE)
        days_ago = random.randint(1, 700)
        created = _days_ago(days_ago)

        symptom_text = template["symptom"].format(
            pct=random.choice([70, 75, 80, 85, 90, 95]),
            action=random.choice(["upgrade", "deployment", "config change", "scale event", "maintenance"]),
            comp=comp,
            load=random.choice(["high", "sustained", "peak", "burst"]),
            operation=random.choice(["export", "import", "sync", "backup"]),
            env=random.choice(ENVIRONMENTS),
            customer=random.choice(CUSTOMERS),
            job_name=random.choice(["daily_agg", "monthly_rollup", "hourly_sync", "realtime_process"]),
            latency=random.choice([5, 10, 30, 60]),
            ver=ver,
            workflow_name=random.choice(["order_processing", "user_onboarding", "billing_cycle", "report_generation"]),
            state=random.choice(["pending_approval", "waiting_external", "retry", "compensating"]),
            data_type=random.choice(["json", "parquet", "avro", "protobuf"]),
        )

        error_sig = template["error"].format(
            comp=comp,
            load=random.choice(["high", "sustained", "peak", "burst"]),
            ver=ver,
            operation=random.choice(["export", "import", "sync", "backup"]),
            env=random.choice(ENVIRONMENTS),
            region=random.choice(["us-east-1", "us-west-2", "eu-west-1", "ap-southeast-1"]),
            field=random.choice(["created_at", "updated_at", "customer_id", "session_id"]),
            service=random.choice(["payment_gateway", "email_service", "sms_provider", "inventory_api"]),
            source=random.choice(["kafka", "kinesis", "pubsub", "eventhub"]),
            event_type=random.choice(["page_view", "purchase", "signup", "error"]),
            event=random.choice(["black_friday", "product_launch", "marketing_campaign", "quarterly_close"]),
            pipeline_name=random.choice(["daily_rollup", "hourly_agg", "realtime_stream", "weekly_summary"]),
            stage=random.choice(["extract", "transform", "load", "validate"]),
            workflow_name=random.choice(["order_processing", "user_onboarding", "billing_cycle", "report_generation"]),
            state=random.choice(["pending_approval", "waiting_external", "retry", "compensating"]),
            latency=random.choice([5, 10, 30, 60]),
            volume=random.choice([10, 50, 100, 500]),
            query_type=random.choice(["fuzzy", "wildcard", "regex", "geo"]),
            field=random.choice(["created_at", "updated_at", "customer_id", "session_id"]),
            query_timeout=random.choice([30, 60, 120]),
            buffer_size=random.choice([256, 512, 1024, 2048]),
            replicas=random.choice([3, 5, 7, 10]),
            timeout=random.choice([300, 600, 900, 1200]),
            customer=random.choice(CUSTOMERS),
            job_name=random.choice(["daily_agg", "monthly_rollup", "hourly_sync", "realtime_process"]),
            data_type=random.choice(["json", "parquet", "avro", "protobuf"]),
            memory=random.choice([4, 8, 16, 32]),
        )

        root_cause = template["root_cause"].format(
            comp=comp,
            ver=ver,
            action=random.choice(["upgrade", "deployment", "config change", "scale event"]),
            region=random.choice(["us-east-1", "us-west-2", "eu-west-1", "ap-southeast-1"]),
            field=random.choice(["created_at", "updated_at", "customer_id", "session_id"]),
            service=random.choice(["payment_gateway", "email_service", "sms_provider", "inventory_api"]),
            source=random.choice(["kafka", "kinesis", "pubsub", "eventhub"]),
            event_type=random.choice(["page_view", "purchase", "signup", "error"]),
            event=random.choice(["black_friday", "product_launch", "marketing_campaign", "quarterly_close"]),
            pipeline_name=random.choice(["daily_rollup", "hourly_agg", "realtime_stream", "weekly_summary"]),
            stage=random.choice(["extract", "transform", "load", "validate"]),
            workflow_name=random.choice(["order_processing", "user_onboarding", "billing_cycle", "report_generation"]),
            state=random.choice(["pending_approval", "waiting_external", "retry", "compensating"]),
        )

        resolution_steps = _generate_resolution_steps(template, comp, ver)

        case = {
            "case_id": case_id,
            "status": "open" if status in ("open", "in_progress", "escalated", "on_hold") else "resolved",
            "severity": sev,
            "product_version": ver,
            "component": comp,
            "symptoms": symptom_text,
            "error_signature": error_sig,
            "root_cause": root_cause if status != "open" else "under investigation",
            "resolution_steps": resolution_steps if status != "open" else [
                "Collect diagnostic logs",
                "Reproduce in staging environment",
                "Engage engineering team for root cause analysis"
            ],
            "match_keywords": _generate_match_keywords(template, comp, ver),
            "verification_status": "confirmed" if status == "resolved" else ("active" if status in ("open", "in_progress") else "draft"),
            "created_date": created,
            # Extended fields
            "owner": random.choice(OWNERS),
            "assigned_team": random.choice(TEAMS),
            "customer": random.choice(CUSTOMERS),
            "environment": random.choice(ENVIRONMENTS),
            "deployment_type": random.choice(DEPLOYMENT_TYPES),
            "sla_deadline": _generate_sla_deadline(sev, created) if status != "resolved" else None,
            "resolved_date": _days_ago(random.randint(1, days_ago - 1)) if status == "resolved" and days_ago > 1 else None,
            "resolution_time_hours": round(random.uniform(0.5, 72), 1) if status == "resolved" else None,
            "linked_bugs": [f"BUG-{random.randint(3300, 3899)}"] if random.random() > 0.5 else [],
            "linked_playbooks": [f"PB-{random.randint(100, 399)}"] if random.random() > 0.7 else [],
            "tags": random.sample(["regression", "performance", "security", "data_loss", "availability", "upgrade", "config", "capacity", "network", "dependency"], k=random.randint(1, 4)),
            "impact": random.choice([
                f"{random.randint(1, 100)}% of {random.choice(CUSTOMERS)} users affected",
                f"Revenue impact: ${random.randint(1000, 1000000)}/hour",
                f"SLA breach risk: {random.choice(['low', 'medium', 'high', 'critical'])}",
                f"Data consistency risk: {random.choice(['none', 'low', 'medium', 'high'])}",
                f"{random.randint(10, 10000)} requests/minute failing"
            ]),
            "root_cause_category": random.choice(["code_defect", "configuration", "capacity", "network", "dependency", "human_error", "unknown"]),
            "prevention_steps": [
                f"Add monitoring for {comp} {random.choice(['latency', 'error_rate', 'throughput', 'resource_usage'])}",
                f"Implement automated {random.choice(['failover', 'scaling', 'alerting', 'validation'])} for {comp}",
                f"Add {comp} {random.choice(['integration test', 'load test', 'chaos experiment', 'canary analysis'])} to CI/CD"
            ] if status == "resolved" and random.random() > 0.5 else [],
        }
        cases.append(case)

    # Generate 500 Bugs
    for i in range(1, 501):
        bug_id = f"BUG-{3400 + i}"
        template = random.choice(SYMPTOMS_TEMPLATE)
        comp = template["component"]
        ver = random.choice(VERSIONS)
        status = random.choice(STATUSES_BUG)
        days_ago = random.randint(1, 500)

        symptom_text = template["error"].format(
            comp=comp,
            load=random.choice(["high", "sustained", "peak", "burst"]),
            ver=ver,
            operation=random.choice(["export", "import", "sync", "backup"]),
            env=random.choice(ENVIRONMENTS),
            region=random.choice(["us-east-1", "us-west-2", "eu-west-1", "ap-southeast-1"]),
            field=random.choice(["created_at", "updated_at", "customer_id", "session_id"]),
            service=random.choice(["payment_gateway", "email_service", "sms_provider", "inventory_api"]),
            source=random.choice(["kafka", "kinesis", "pubsub", "eventhub"]),
            event_type=random.choice(["page_view", "purchase", "signup", "error"]),
            event=random.choice(["black_friday", "product_launch", "marketing_campaign", "quarterly_close"]),
            pipeline_name=random.choice(["daily_rollup", "hourly_agg", "realtime_stream", "weekly_summary"]),
            stage=random.choice(["extract", "transform", "load", "validate"]),
            workflow_name=random.choice(["order_processing", "user_onboarding", "billing_cycle", "report_generation"]),
            state=random.choice(["pending_approval", "waiting_external", "retry", "compensating"]),
        )

        root_cause = f"Code defect in {comp} module for {ver}: {template['root_cause'].format(comp=comp, ver=ver, action='code change', region='us-east-1', field='timestamp', service='api', source='kafka', event_type='request', event='deploy', pipeline_name='etl', stage='transform', workflow_name='workflow', state='running')}"

        resolution_steps = _generate_resolution_steps(template, comp, ver)

        bug = {
            "bug_id": bug_id,
            "status": status,
            "product_version": ver,
            "component": comp,
            "symptoms": symptom_text,
            "error_signature": f"ERR-{comp.upper()}-{random.randint(1000, 9999)}",
            "root_cause": root_cause if status in ("closed", "resolved", "fix_in_progress") else "under investigation",
            "resolution_steps": resolution_steps if status in ("closed", "resolved", "fix_in_progress") else [
                "Reproduce issue in test environment",
                "Identify root cause in codebase",
                "Develop and test fix",
                "Prepare release notes"
            ],
            "match_keywords": _generate_match_keywords(template, comp, ver),
            "verification_status": random.choice(VERIFICATIONS) if status in ("closed", "resolved") else ("active" if status in ("open", "fix_in_progress", "under_investigation") else "draft"),
            "affected_cases": [f"CASE-{random.randint(9101, 9600)}"] if random.random() > 0.3 else [],
            "created_date": _days_ago(days_ago),
            # Extended fields
            "owner": random.choice(OWNERS),
            "assigned_team": random.choice(TEAMS),
            "fix_version": f"{ver}.{random.randint(1, 5)}" if status in ("closed", "resolved") else (f"{ver}.{random.randint(1, 5)}" if status == "fix_in_progress" else None),
            "fix_date": _days_ago(random.randint(1, days_ago - 1)) if status in ("closed", "resolved") and days_ago > 1 else None,
            "regression_risk": random.choice(["low", "medium", "high"]),
            "test_coverage": random.choice([
                "unit_test_added",
                "integration_test_added",
                "e2e_test_added",
                "load_test_added",
                "chaos_test_added",
                "no_test_coverage",
                "manual_verification_only"
            ]),
            "related_bugs": [f"BUG-{random.randint(3300, 3899)}"] if random.random() > 0.8 else [],
            "cve": f"CVE-2026-{random.randint(10000, 99999)}" if random.random() > 0.95 else None,
            "severity": random.choice(SEVERITIES),
            "priority": random.choice(["P0", "P1", "P2", "P3"]),
            "labels": random.sample(["regression", "performance", "security", "data_loss", "availability", "memory_leak", "race_condition", "deadlock", "resource_exhaustion", "api_breaking"], k=random.randint(1, 4)),
        }
        bugs.append(bug)

    # Generate 200 Playbooks
    PLAYBOOK_PURPOSES = ["mitigation", "diagnostic", "recovery", "investigation", "onboarding", "maintenance"]
    PLAYBOOK_CATEGORIES = ["performance", "availability", "security", "data_integrity", "capacity", "operations"]

    for i in range(1, 201):
        pb_id = f"PB-{200 + i}"
        template = random.choice(SYMPTOMS_TEMPLATE)
        comp = template["component"]
        ver = random.choice(VERSIONS)
        purpose = random.choice(PLAYBOOK_PURPOSES)
        category = random.choice(PLAYBOOK_CATEGORIES)

        # Generate contextual actions based on purpose
        if purpose == "mitigation":
            actions = [
                f"Confirm symptom: {template['symptom'].format(pct=80, action='upgrade', comp=comp, load='high', operation='sync', env='production')}",
                f"Apply {comp} configuration workaround for {ver}",
                f"Monitor {comp} metrics for improvement",
                f"Validate fix with synthetic load test",
                f"Document resolution and update runbook"
            ]
        elif purpose == "diagnostic":
            actions = [
                f"Capture {comp} service logs for the failure window",
                f"Record {comp} memory profiles and heap dumps",
                f"Collect environment details (version: {ver}, config, recent changes)",
                f"Run {comp} diagnostic checklist",
                f"Escalate to engineering with collected diagnostics"
            ]
        elif purpose == "recovery":
            actions = [
                f"Assess {comp} service health and data integrity",
                f"Execute {comp} recovery procedure for {ver}",
                f"Verify data consistency across {comp} replicas",
                f"Restore {comp} service to normal operation",
                f"Post-recovery validation and monitoring"
            ]
        elif purpose == "investigation":
            actions = [
                f"Gather {comp} logs, metrics, and traces",
                f"Analyze {comp} error patterns and correlations",
                f"Review recent {comp} deployments and config changes",
                f"Formulate and test hypotheses",
                f"Document findings and root cause"
            ]
        elif purpose == "onboarding":
            actions = [
                f"Review {comp} architecture documentation",
                f"Set up {comp} development environment",
                f"Run {comp} integration test suite",
                f"Shadow {comp} on-call rotation",
                f"Complete {comp} certification checklist"
            ]
        else:  # maintenance
            actions = [
                f"Schedule {comp} maintenance window",
                f"Apply {comp} updates for {ver}",
                f"Run {comp} health checks post-maintenance",
                f"Validate {comp} performance benchmarks",
                f"Update {comp} runbooks and documentation"
            ]

        pb = {
            "playbook_id": pb_id,
            "status": "approved" if random.random() > 0.2 else "draft",
            "product_version": ver,
            "component": comp,
            "title": f"{purpose.title()} playbook for {comp.title()} in {ver}",
            "summary": f"{purpose.title()} runbook for {comp} {ver} issues: {template['symptom'].format(pct=80, action='issue', comp=comp, load='high', operation='sync', env='production')}",
            "actions": actions,
            "match_keywords": _generate_match_keywords(template, comp, ver) + [purpose, category],
            "verification_status": "approved" if random.random() > 0.2 else "draft",
            "applicable_cases": [f"CASE-{random.randint(9101, 9600)}"] if random.random() > 0.5 else [],
            "created_date": _days_ago(random.randint(1, 400)),
            # Extended fields
            "author": random.choice(OWNERS),
            "reviewer": random.choice([o for o in OWNERS if o != pb.get("author", "")]),
            "approval_date": _days_ago(random.randint(1, 200)) if random.random() > 0.2 else None,
            "purpose": purpose,
            "category": category,
            "estimated_time_minutes": random.choice([15, 30, 45, 60, 90, 120]),
            "required_access": random.sample(["admin", "logs_access", "config_management", "profiling_tools", "deployment_access", "database_access", "network_access"], k=random.randint(1, 4)),
            "rollback_steps": [
                f"Revert {comp} configuration changes",
                f"Restart {comp} service if needed",
                f"Validate service health"
            ] if purpose in ("mitigation", "recovery", "maintenance") else [],
            "success_criteria": [
                f"{comp} service operating within normal parameters",
                f"No error signatures in {comp} logs",
                f"Key metrics within expected ranges"
            ],
            "related_playbooks": [f"PB-{random.randint(100, 399)}"] if random.random() > 0.7 else [],
            "version_history": [
                {"version": "1.0", "date": _days_ago(random.randint(200, 400)), "author": random.choice(OWNERS), "changes": "Initial version"},
                {"version": "1.1", "date": _days_ago(random.randint(100, 200)), "author": random.choice(OWNERS), "changes": "Updated for " + ver},
                {"version": "1.2", "date": _days_ago(random.randint(1, 100)), "author": random.choice(OWNERS), "changes": "Added " + purpose + " steps"}
            ] if random.random() > 0.5 else [],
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
    print(f"Components covered: {set(c['component'] for c in cases)}")
    print(f"Versions covered: {set(c['product_version'] for c in cases)}")
    print(f"Severities: {set(c['severity'] for c in cases)}")


if __name__ == "__main__":
    generate_synthetic_data()