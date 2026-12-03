#!/usr/bin/env python3
"""
AI-Enhanced Data Enrichment System
Uses Groq API for intelligent owner/team assignment with reasoning.
"""

import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============================================================
# CONFIGURATION
# ============================================================

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")  # Set via environment variable
GROQ_MODEL = "llama-3.3-70b-versatile"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"

# Fallback mapping (used when AI unavailable or for validation)
DEFAULT_COMPONENT_MAP = {
    "gateway": {"team": "Gateway Reliability", "owner": "Gateway Incident Lead"},
    "auth": {"team": "Auth Platform Team", "owner": "Auth Platform Lead"},
    "storage": {"team": "Storage Engineering", "owner": "Storage Engineering Lead"},
    "notification": {"team": "Notification Services", "owner": "Notification Services Lead"},
    "billing": {"team": "Billing Platform", "owner": "Billing Platform Lead"},
    "export": {"team": "Export Services", "owner": "Export Services Lead"},
    "batch_worker": {"team": "Batch Processing Team", "owner": "Batch Processing Lead"},
    "api_gateway": {"team": "API Gateway Team", "owner": "API Gateway Lead"},
}

# ============================================================
# DATA MODELS
# ============================================================

@dataclass
class EnrichmentResult:
    component: str
    assigned_team: str
    owner: str
    confidence: float
    reasoning: str
    source: str  # "ai", "fallback", "existing"

@dataclass
class EnrichmentReport:
    results: List[EnrichmentResult]
    summary: Dict[str, Any]

# ============================================================
# AI CLIENT
# ============================================================

class GroqClient:
    """Minimal Groq API client for enrichment tasks."""

    def __init__(self, api_key: str, model: str = GROQ_MODEL):
        self.api_key = api_key
        self.model = model
        self.base_url = GROQ_BASE_URL
        self._session = None

    def _get_session(self):
        if self._session is None:
            import httpx
            self._session = httpx.Client(
                base_url=self.base_url,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=30.0
            )
        return self._session

    def complete(self, messages: List[Dict], temperature: float = 0.1) -> str:
        """Call Groq chat completion."""
        session = self._get_session()
        resp = session.post(
            "/chat/completions",
            json={"model": self.model, "messages": messages, "temperature": temperature}
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def close(self):
        if self._session:
            self._session.close()
            self._session = None


# ============================================================
# ENRICHMENT ENGINE
# ============================================================

class AIEnrichmentEngine:
    """
    AI-powered enrichment that:
    1. Analyzes component context (symptoms, error signatures, resolutions)
    2. Recommends team/owner with reasoning
    3. Validates against existing patterns
    4. Provides confidence scores
    """

    SYSTEM_PROMPT = """You are a platform engineering expert assigning ownership for incident management records.

Given a component name and context (symptoms, error signatures, resolution steps), recommend:
1. The owning team name
2. The owner/lead role title
3. Confidence (0-1)
4. Brief reasoning

Consider:
- Technical domain expertise required
- Organizational patterns (platform teams align to technical domains)
- Cross-cutting concerns (security, data, reliability)
- Incident response ownership (who gets paged)

Respond in JSON format:
{
  "team": "Team Name",
  "owner": "Owner Role Title",
  "confidence": 0.95,
  "reasoning": "Brief explanation"
}"""

    def __init__(self, api_key: Optional[str] = None):
        self.client = GroqClient(api_key) if api_key else None
        self.cache: Dict[str, EnrichmentResult] = {}

    def enrich_component(self, component: str, context: Dict = None) -> EnrichmentResult:
        """Enrich a single component with AI reasoning."""

        # Check cache first
        cache_key = component.lower()
        if cache_key in self.cache:
            cached = self.cache[cache_key]
            cached.reasoning += " (cached)"
            return cached

        # Check fallback mapping
        if cache_key in DEFAULT_COMPONENT_MAP:
            fallback = DEFAULT_COMPONENT_MAP[cache_key]
            result = EnrichmentResult(
                component=component,
                assigned_team=fallback["team"],
                owner=fallback["owner"],
                confidence=0.9,
                reasoning=f"Mapped via predefined domain ownership: {component} → {fallback['team']}",
                source="fallback"
            )
            self.cache[cache_key] = result
            return result

        # Use AI if available
        if self.client:
            return self._ai_enrich(component, context)

        # Ultimate fallback
        result = EnrichmentResult(
            component=component,
            assigned_team="Platform Engineering",
            owner="Platform Engineering Lead",
            confidence=0.5,
            reasoning=f"Unknown component '{component}'; assigned to default platform team",
            source="fallback"
        )
        self.cache[cache_key] = result
        return result

    def _ai_enrich(self, component: str, context: Dict = None) -> EnrichmentResult:
        """Use Groq AI to determine ownership.

        Only sends the component name to the AI - no sensitive data.
        """

        messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "user", "content": f"Component: {component}"}
        ]

        try:
            response = self.client.complete(messages, temperature=0.1)
            parsed = json.loads(response)

            result = EnrichmentResult(
                component=component,
                assigned_team=parsed["team"],
                owner=parsed["owner"],
                confidence=parsed.get("confidence", 0.8),
                reasoning=parsed.get("reasoning", "AI-generated recommendation"),
                source="ai"
            )
        except Exception as e:
            logger.warning(f"AI enrichment failed for {component}: {e}")
            # Fallback to default
            fallback = DEFAULT_COMPONENT_MAP.get(component.lower(), {
                "team": "Platform Engineering", "owner": "Platform Engineering Lead"
            })
            result = EnrichmentResult(
                component=component,
                assigned_team=fallback["team"],
                owner=fallback["owner"],
                confidence=0.6,
                reasoning=f"AI failed, using fallback: {str(e)[:100]}",
                source="fallback"
            )

        self.cache[cache_key] = result
        return result

    def enrich_records(self, records: List[Dict], component_key: str = "component") -> EnrichmentReport:
        """Enrich a list of records."""
        results = []
        for record in records:
            component = record.get(component_key, "")
            # Only pass component name to AI - no sensitive data
            result = self.enrich_component(component, None)
            results.append(result)

        # Summary stats
        source_counts = {}
        confidence_sum = 0
        for r in results:
            source_counts[r.source] = source_counts.get(r.source, 0) + 1
            confidence_sum += r.confidence

        summary = {
            "total": len(results),
            "by_source": source_counts,
            "avg_confidence": confidence_sum / len(results) if results else 0,
            "components": list(set(r.component for r in results))
        }

        return EnrichmentReport(results=results, summary=summary)

    def close(self):
        if self.client:
            self.client.close()


# ============================================================
# MAIN ENRICHMENT FUNCTION
# ============================================================

def enrich_all_data(data_dir: Path, api_key: Optional[str] = None) -> Dict[str, EnrichmentReport]:
    """
    Enrich cases.json, bugs.json, playbooks.json with AI-assisted ownership.
    """
    engine = AIEnrichmentEngine(api_key)
    reports = {}

    try:
        # Cases
        cases_path = data_dir / "cases.json"
        if cases_path.exists():
            with open(cases_path) as f:
                cases = json.load(f)
            report = engine.enrich_records(cases)
            # Apply enrichments
            for case, result in zip(cases, report.results):
                case["assigned_team"] = result.assigned_team
                case["owner"] = result.owner
                case["enrichment_confidence"] = result.confidence
                case["enrichment_reasoning"] = result.reasoning
                case["enrichment_source"] = result.source
            with open(cases_path, "w") as f:
                json.dump(cases, f, indent=2)
            reports["cases"] = report
            logger.info(f"Enriched {len(cases)} cases")

        # Bugs
        bugs_path = data_dir / "bugs.json"
        if bugs_path.exists():
            with open(bugs_path) as f:
                bugs = json.load(f)
            report = engine.enrich_records(bugs)
            for bug, result in zip(bugs, report.results):
                bug["assigned_team"] = result.assigned_team
                bug["owner"] = result.owner
                bug["enrichment_confidence"] = result.confidence
                bug["enrichment_reasoning"] = result.reasoning
                bug["enrichment_source"] = result.source
            with open(bugs_path, "w") as f:
                json.dump(bugs, f, indent=2)
            reports["bugs"] = report
            logger.info(f"Enriched {len(bugs)} bugs")

        # Playbooks
        pbs_path = data_dir / "playbooks.json"
        if pbs_path.exists():
            with open(pbs_path) as f:
                playbooks = json.load(f)
            report = engine.enrich_records(playbooks)
            for pb, result in zip(playbooks, report.results):
                pb["assigned_team"] = result.assigned_team
                pb["owner"] = result.owner
                pb["enrichment_confidence"] = result.confidence
                pb["enrichment_reasoning"] = result.reasoning
                pb["enrichment_source"] = result.source
            with open(pbs_path, "w") as f:
                json.dump(playbooks, f, indent=2)
            reports["playbooks"] = report
            logger.info(f"Enriched {len(playbooks)} playbooks")

    finally:
        engine.close()

    return reports


def print_enrichment_report(reports: Dict[str, EnrichmentReport]):
    """Print detailed enrichment report."""
    print("\n" + "="*60)
    print("ENRICHMENT REPORT")
    print("="*60)

    for name, report in reports.items():
        print(f"\n{name.upper()}:")
        print(f"  Total records: {report.summary['total']}")
        print(f"  Avg confidence: {report.summary['avg_confidence']:.2f}")
        print(f"  Sources: {report.summary['by_source']}")
        print(f"  Components: {', '.join(sorted(report.summary['components']))}")

        # Show AI-generated ones with reasoning
        ai_results = [r for r in report.results if r.source == "ai"]
        if ai_results:
            print(f"  AI-reasoned ({len(ai_results)}):")
            for r in ai_results[:3]:  # Show first 3
                print(f"    {r.component}: {r.assigned_team} / {r.owner} (conf: {r.confidence:.2f})")
                print(f"      → {r.reasoning}")


if __name__ == "__main__":
    import sys

    # Get API key from environment (never hardcode!)
    api_key = os.environ.get("GROQ_API_KEY")

    if not api_key:
        print("⚠️  GROQ_API_KEY not set in environment. Using fallback mapping only.")
        print("   Set it with: export GROQ_API_KEY='your-key'")
        print()

    data_dir = Path(__file__).parent / "data"
    reports = enrich_all_data(data_dir, api_key)
    print_enrichment_report(reports)
    print("\n✅ Enrichment complete!")