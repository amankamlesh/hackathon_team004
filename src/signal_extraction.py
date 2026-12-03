# Signal Extraction - Parses customer problem statements into structured diagnostic attributes

import re
from taxonomy import ALIASES, normalize_component
from evidence import negated
from typing import Dict, List, Any, Optional

# Symptom detection patterns
SYMPTOM_PATTERNS = [
    r"stall(?:ing)?(?: at \d+%?)?",
    r"timeout(?:s)?",
    r"hang(?:ing|s)?",
    r"fail(?:ure|ures|ing|ed|s)?",
    r"error(?:s)?",
    r"crash(?:es|ing|ed)?",
    r"corrupt(?:ion|ed)?",
    r"memory leak",
    r"connection reset",
    r"data loss",
    r"slow(?:ness)?",
    r"latenc(y|ies)",
    r"throughput drop",
    r"queue(?:d|ing)? backlog",
    r"deadlock",
    r"race condition",
    r"unavailable",
    r"degraded",
]

# Version detection patterns
VERSION_PATTERNS = [
    r"\bv\d+\.\d+(?:\.\d+)?\b",
    r"\bversion\s+\d+(?:\.\d+)+",
]

# Component detection patterns
COMPONENT_KEYWORDS = [
    "gateway", "auth", "storage", "batch worker", "batch sync", "export", "sync",
    "api_gateway", "notification", "billing", "monitoring", "search", "analytics",
    "workflow", "ingestion", "batch_worker", "api gateway", "batch"
]

# Recent-change / environment patterns
ENVIRONMENT_PATTERNS = [
    r"(?:since|after) (?:upgrading|updating)(?: our)? [\w ]*? to \S+",
    r"(?:since|after) (?:yesterday's|last night's|the) update",
    r"since upgrading [^,.]*",
    r"after yesterday's update",
    r"under (?:high |low )?(?:latency|load)",
    r"in (?:prod|production|staging|dev|test|qa) environment",
    r"on (?:kubernetes|k8s|docker|on-prem|cloud|aws|azure|gcp)",
]

# Owner/team patterns
OWNER_PATTERNS = [
    r"(?:assigned to|owner|owned by|handled by)\s+(\w+)",
    r"team\s+(\w+)",
]

# Customer patterns
CUSTOMER_PATTERNS = [
    r"(?:customer|client|tenant)\s+(\w+)",
    r"for\s+(\w+)(?:\s+customer|\s+client)?",
]

# Severity patterns
SEVERITY_PATTERNS = [
    r"\b(s[1-4])\b",
    r"\b(critical|high|medium|low)\b",
    r"\b(severity\s+[1-4])\b",
    r"\b(p[1-4])\b",
]

# Deployment type patterns
DEPLOYMENT_PATTERNS = [
    r"\b(kubernetes|k8s|docker|on-premises|on-prem|cloud|aws|azure|gcp)\b",
    r"\b(self-hosted|managed|serverless)\b",
]

# Tag/keyword patterns
TAG_PATTERNS = [
    r"(?:tag|label|category)\s+(\w+)",
    r"#(\w+)",
]

STOP_WORDS = {
    "the", "and", "or", "but", "is", "are", "was", "were", "has", "have", "had",
    "will", "would", "could", "should", "can", "cannot", "not", "with",
    "for", "from", "that", "this", "these", "those", "they", "their", "them",
    "you", "your", "we", "our", "been", "being", "than", "then", "its", "it",
    "she", "he", "his", "her", "who", "what", "when", "where", "why", "how",
    "all", "any", "both", "each", "few", "more", "most", "other", "some",
    "such", "nor", "only", "own", "same", "so", "too", "very", "just", "now",
    "even", "though", "although", "while", "since", "after", "before",
    "into", "onto", "over", "under", "out", "up", "down", "off", "above",
    "look", "looks", "looking", "seem", "seems", "appear", "appears",
}


def extract_signals(text: str) -> Dict[str, Any]:
    """
    Deconstruct an unstructured customer description into structured
    diagnostic attributes.

    Returns:
        {
            "symptoms": [...],
            "error_signatures": [...],
            "product_version": "v4.2" | None,
            "component": "gateway" | None,
            "recent_changes": [...],
            "match_keywords": [...],
            "owner": "...",
            "team": "...",
            "customer": "...",
            "severity": "...",
            "deployment_type": "...",
            "environment": {...},
            "tags": [...],
            "root_cause_category": "...",
        }
    """
    if not text or not text.strip():
        return {
            "symptoms": [],
            "error_signatures": [],
            "product_version": None,
            "component": None,
            "recent_changes": [],
            "match_keywords": [],
            "owner": None,
            "team": None,
            "customer": None,
            "severity": None,
            "deployment_type": None,
            "environment": {},
            "resource_state": {},
            "absent_symptoms": [],
            "previous_version": None,
            "search_text": "",
            "tags": [],
            "root_cause_category": None,
        }

    lowered = text.lower()

    # 0. Environment detection (OS, region, deployment)
    environment = {}
    for name, pattern in {'os': r'\b(?:linux|windows|macos|ubuntu|debian|rhel)\b',
                          'region': r'\b(?:[a-z]{2}-(?:west|east|south|north|central)(?:-[a-z]+)?-\d|(?:us|europe|asia)-(?:west|east|south|north|central)\d)\b',
                          'deployment': r'\b(?:kubernetes|docker|on-premises|on-prem|cloud)\b'}.items():
        match = re.search(pattern, lowered)
        if match and not negated(text, match.start()):
            environment[name] = match.group(0)

    # 0b. Resource state
    resource_state = {}
    both = re.search(r'\bcpu\s+and\s+memory\s+(?:(?:look|are|is)\s+)?(normal|high|low)\b', lowered)
    if both and not negated(text, both.start()):
        resource_state.update(cpu=both.group(1), memory=both.group(1))
    for resource in ('cpu', 'memory'):
        match = re.search(r'\b' + resource + r'\s+(?:(?:usage|is|looks)\s+)*(normal|high|low|\d+%)', lowered)
        if match and not negated(text, match.start()):
            resource_state[resource] = match.group(1)

    # 1. Product version
    version_match = None
    for pattern in VERSION_PATTERNS:
        m = re.search(pattern, lowered)
        if m:
            raw = m.group(0)
            # Normalize: "version 4.2" -> "v4.2"
            version_match = raw.replace("version ", "v") if raw.startswith("version") else raw
            break
    transition = re.search(r'\b(?:upgrad\w*|updat\w*|migrat\w*|rollback|rolled back)\b[^.;\n]{0,70}?\bfrom\s+(?:version\s+)?v?(\d+\.\d+(?:\.\d+)?)\s+to\s+(?:version\s+)?v?(\d+\.\d+(?:\.\d+)?)', lowered)
    previous_version = None
    if transition:
        previous_version, version_match = 'v' + transition.group(1), 'v' + transition.group(2)

    # 2. Component
    component_match = None
    for kw in COMPONENT_KEYWORDS + list(ALIASES):
        if re.search(r'(?<!\w)' + re.escape(kw) + r'(?!\w)', lowered):
            component_match = normalize_component(kw)
            break

    # 3. Symptoms
    symptoms: List[str] = []
    absent_symptoms = []
    masked = list(lowered)
    for pattern in SYMPTOM_PATTERNS:
        for m in re.finditer(r'\b(?:' + pattern + r')\b', lowered):
            if negated(lowered, m.start()):
                absent_symptoms.append(m.group(0))
                masked[m.start():m.end()] = ' ' * (m.end() - m.start())
            else:
                symptoms.append(m.group(0))
    positive_text = ''.join(masked)
    symptoms = list(dict.fromkeys(symptoms))  # de-dup, preserve order

    # 3b. Fallback: pull sentences mentioning technical distress
    if not symptoms:
        for sent in re.split(r"[.!?]", positive_text):
            sent = sent.strip()
            if (
                10 < len(sent) < 200
                and re.search(r'\b(?:timeout|stall|fail|error|hang|crash|corrupt|leak|slow|latency|throughput|queue|deadlock|race|unavailable|degraded)\w*\b', sent)
            ):
                symptoms.append(sent)

    # 4. Recent changes / environment
    recent_changes: List[str] = []
    for pattern in ENVIRONMENT_PATTERNS:
        for m in re.finditer(pattern, lowered):
            recent_changes.append(m.group(0).strip())
    recent_changes = list(dict.fromkeys(recent_changes))[:5]

    # 5. Match keywords (technical tokens minus stop words)
    tokens = re.findall(r"\b[a-z][a-z0-9]{2,}\b", positive_text)
    keywords: List[str] = []
    seen = set()
    for t in tokens:
        if t in STOP_WORDS or t in seen:
            continue
        seen.add(t)
        keywords.append(t)
    match_keywords = keywords[:15]

    # 6. Owner/Team extraction
    owner = None
    team = None
    for pattern in OWNER_PATTERNS:
        m = re.search(pattern, lowered)
        if m:
            val = m.group(1).strip()
            if "team" in pattern.lower():
                team = val
            else:
                owner = val
            break

    # 7. Customer extraction
    customer = None
    for pattern in CUSTOMER_PATTERNS:
        m = re.search(pattern, lowered)
        if m:
            customer = m.group(1).strip()
            break

    # 8. Severity extraction
    severity = None
    for pattern in SEVERITY_PATTERNS:
        m = re.search(pattern, lowered)
        if m:
            val = m.group(1).strip().upper()
            if val.startswith('S') or val.startswith('P'):
                severity = val
            elif val in ('CRITICAL', 'HIGH'):
                severity = 'S1'
            elif val == 'MEDIUM':
                severity = 'S2'
            elif val == 'LOW':
                severity = 'S3'
            break

    # 9. Deployment type extraction
    deployment_type = None
    for pattern in DEPLOYMENT_PATTERNS:
        m = re.search(pattern, lowered)
        if m:
            deployment_type = m.group(1).strip().lower()
            if deployment_type in ('k8s', 'kubernetes'):
                deployment_type = 'kubernetes'
            break

    # 10. Tags extraction
    tags = []
    for pattern in TAG_PATTERNS:
        for m in re.finditer(pattern, lowered):
            tag = m.group(1).strip().lower()
            if tag not in tags:
                tags.append(tag)

    # 11. Root cause category inference (from symptoms/patterns)
    root_cause_category = infer_root_cause_category(symptoms, component_match, text)

    # 12. Error signatures
    error_signatures = list(dict.fromkeys(m.group(0).upper() for m in re.finditer(
        r'\b(?:ERR(?:OR)?[-_][A-Z0-9]+(?:[-_][A-Z0-9]+)*|HTTP\s+[45]\d{2}|0x[0-9A-F]{4,})\b', text, re.I)
        if not negated(text, m.start())))

    return {
        "symptoms": symptoms[:10],
        "error_signatures": error_signatures,
        "environment": environment,
        "resource_state": resource_state,
        "absent_symptoms": list(dict.fromkeys(absent_symptoms)),
        "previous_version": previous_version,
        "search_text": positive_text,
        "product_version": version_match,
        "component": component_match,
        "recent_changes": recent_changes,
        "match_keywords": match_keywords,
        "owner": owner,
        "team": team,
        "customer": customer,
        "severity": severity,
        "deployment_type": deployment_type,
        "tags": tags,
        "root_cause_category": root_cause_category,
    }


def infer_root_cause_category(symptoms: List[str], component: str, text: str) -> Optional[str]:
    """Infer root cause category from symptoms and component."""
    if not symptoms:
        return None

    joined = " ".join(symptoms).lower()
    text_lower = text.lower()

    # Configuration-related
    if any(kw in joined for kw in ["config", "setting", "parameter", "misconfig", "wrong config"]):
        return "configuration"

    # Resource exhaustion
    if any(kw in joined for kw in ["memory leak", "oom", "out of memory", "cpu", "high memory", "exhaustion"]):
        return "resource_exhaustion"

    # Network/connectivity
    if any(kw in joined for kw in ["connection reset", "timeout", "network", "dns", "connect"]):
        return "network"

    # Data corruption
    if any(kw in joined for kw in ["corrupt", "data loss", "inconsistent", "integrity"]):
        return "data_corruption"

    # Concurrency
    if any(kw in joined for kw in ["deadlock", "race condition", "concurrent", "lock"]):
        return "concurrency"

    # Dependency/service
    if any(kw in joined for kw in ["downstream", "upstream", "dependency", "service unavailable", "external"]):
        return "dependency"

    # Code bug
    if any(kw in joined for kw in ["bug", "defect", "logic error", "null pointer", "exception"]):
        return "code_defect"

    # Capacity/performance
    if any(kw in joined for kw in ["slow", "latency", "throughput", "queue", "backlog", "degraded"]):
        return "capacity"

    # Deployment/infrastructure
    if any(kw in text_lower for kw in ["deploy", "rollout", "release", "upgrade", "migration", "infrastructure"]):
        return "deployment"

    # Security
    if any(kw in joined for kw in ["auth", "permission", "access denied", "unauthorized", "security"]):
        return "security"

    return "unknown"


def extract_version_from_text(text: str) -> Optional[str]:
    """Extract the first version-like token from text (e.g. 'v4.2')."""
    if not text:
        return None
    m = re.search(r"\bv?\d+\.\d+(?:\.\d+)?\b", text.lower())
    if m:
        raw = m.group(0)
        return raw if raw.startswith("v") else f"v{raw}"
    return None


def extract_component_from_text(text: str) -> Optional[str]:
    """Extract the first known component keyword from text."""
    if not text:
        return None
    lowered = text.lower()
    for comp in COMPONENT_KEYWORDS + list(ALIASES):
        if re.search(r'(?<!\w)' + re.escape(comp) + r'(?!\w)', lowered):
            return normalize_component(comp)
    return None


def detect_symptom_type(symptoms: List[str]) -> Optional[str]:
    """
    Classify the primary symptom type.
    Returns one of: 'timeout', 'stall', 'failure', 'hang', 'crash',
    'corruption', 'leak', 'reset', or None.
    """
    if not symptoms:
        return None
    joined = " ".join(symptoms).lower()
    checks = [
        ("timeout", "timeout"),
        ("stall", "stall"),
        ("corrupt", "corruption"),
        ("memory leak", "leak"),
        ("connection reset", "reset"),
        ("fail", "failure"),
        ("hang", "hang"),
        ("crash", "crash"),
        ("slow", "performance"),
        ("latency", "performance"),
        ("throughput", "performance"),
        ("deadlock", "concurrency"),
        ("race", "concurrency"),
    ]
    for needle, label in checks:
        if needle in joined:
            return label
    return "other"