# Signal Extraction - Parses customer problem statements into structured diagnostic attributes

import re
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
]

# Version detection patterns
VERSION_PATTERNS = [
    r"\bv\d+\.\d+(?:\.\d+)?\b",
    r"\bversion\s+\d+(?:\.\d+)+",
]

# Component detection patterns
COMPONENT_KEYWORDS = ["gateway", "auth", "storage", "batch worker", "batch sync", "export", "sync"]

# Recent-change / environment patterns
ENVIRONMENT_PATTERNS = [
    r"(?:since|after) (?:upgrading|updating)(?: our)? [\w ]*? to \S+",
    r"(?:since|after) (?:yesterday's|last night's|the) update",
    r"since upgrading [^,.]*",
    r"after yesterday's update",
    r"under (?:high |low )?(?:latency|load)",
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
        }

    lowered = text.lower()

    # 1. Product version
    version_match = None
    for pattern in VERSION_PATTERNS:
        m = re.search(pattern, lowered)
        if m:
            raw = m.group(0)
            # Normalize: "version 4.2" -> "v4.2"
            version_match = raw.replace("version ", "v") if raw.startswith("version") else raw
            break

    # 2. Component
    component_match = None
    for kw in COMPONENT_KEYWORDS:
        if kw in lowered:
            component_match = kw
            break

    # 3. Symptoms
    symptoms: List[str] = []
    for pattern in SYMPTOM_PATTERNS:
        for m in re.finditer(pattern, lowered):
            symptoms.append(m.group(0))
    symptoms = list(dict.fromkeys(symptoms))  # de-dup, preserve order

    # 3b. Fallback: pull sentences mentioning technical distress
    if not symptoms:
        for sent in re.split(r"[.!?]", lowered):
            sent = sent.strip()
            if (
                10 < len(sent) < 200
                and any(kw in sent for kw in ("timeout", "stall", "fail", "error", "hang", "crash", "corrupt", "leak"))
            ):
                symptoms.append(sent)

    # 4. Recent changes / environment
    recent_changes: List[str] = []
    for pattern in ENVIRONMENT_PATTERNS:
        for m in re.finditer(pattern, lowered):
            recent_changes.append(m.group(0).strip())
    recent_changes = list(dict.fromkeys(recent_changes))[:5]

    # 5. Match keywords (technical tokens minus stop words)
    tokens = re.findall(r"\b[a-z][a-z0-9]{2,}\b", lowered)
    keywords: List[str] = []
    seen = set()
    for t in tokens:
        if t in STOP_WORDS or t in seen:
            continue
        seen.add(t)
        keywords.append(t)
    match_keywords = keywords[:15]

    return {
        "symptoms": symptoms[:10],
        "error_signatures": [],
        "product_version": version_match,
        "component": component_match,
        "recent_changes": recent_changes,
        "match_keywords": match_keywords,
    }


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
    for comp in COMPONENT_KEYWORDS:
        if comp in lowered:
            return comp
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
    ]
    for needle, label in checks:
        if needle in joined:
            return label
    return "other"
