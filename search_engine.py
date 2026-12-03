#!/usr/bin/env python3
"""
AI-Enhanced Search Engine for Incident Management Data
Uses Groq API for semantic search, query analysis, and result ranking.
"""

import json
import os
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============================================================
# CONFIGURATION
# ============================================================

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
GROQ_MODEL = "llama-3.3-70b-versatile"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"

DATA_DIR = Path(__file__).parent / "data"

# ============================================================
# DATA MODELS
# ============================================================

@dataclass
class SearchResult:
    record: Dict
    score: float
    matched_fields: List[str]
    reasoning: str

@dataclass
class SearchResponse:
    query: str
    results: List[SearchResult]
    total_found: int
    ai_summary: str
    suggestions: List[str]

# ============================================================
# GROQ CLIENT
# ============================================================

class GroqClient:
    """Minimal Groq API client for search tasks."""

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
# SEARCH ENGINE
# ============================================================

class AISearchEngine:
    """
    AI-powered search that:
    1. Analyzes query intent and extracts key entities
    2. Searches records using keyword + semantic matching
    3. Uses AI to re-rank and provide reasoning
    4. Generates summary and follow-up suggestions
    """

    SYSTEM_PROMPT = """You are an incident management search analyst.

Given a user query and a set of candidate records (cases, bugs, playbooks), your task is to:
1. Score each record for relevance (0-1)
2. Provide brief reasoning for top matches
3. Generate a summary explaining the search results
4. Suggest related queries

Consider:
- Component match (gateway, auth, storage, etc.)
- Symptom/error similarity
- Severity and status alignment
- Keyword overlap
- Root cause relevance

Respond in JSON format:
{
  "ranked_results": [
    {"index": 0, "score": 0.95, "reasoning": "..."},
    {"index": 1, "score": 0.87, "reasoning": "..."}
  ],
  "summary": "Overall summary of results",
  "suggestions": ["related query 1", "related query 2"]
}"""

    def __init__(self, api_key: Optional[str] = None):
        self.client = GroqClient(api_key) if api_key else None
        self.cases: List[Dict] = []
        self.bugs: List[Dict] = []
        self.playbooks: List[Dict] = []
        self._load_data()

    def _load_data(self):
        """Load all data files."""
        for name, attr in [("cases.json", "cases"), ("bugs.json", "bugs"), ("playbooks.json", "playbooks")]:
            path = DATA_DIR / name
            if path.exists():
                with open(path) as f:
                    setattr(self, attr, json.load(f))
                logger.info(f"Loaded {len(getattr(self, attr))} {name.replace('.json', '')}")

    def _keyword_search(self, query: str, records: List[Dict], top_k: int = 20) -> List[Dict]:
        """Fast keyword-based pre-filtering."""
        query_lower = query.lower()
        query_terms = query_lower.split()

        scored = []
        for record in records:
            score = 0
            matched = []

            # Check component
            comp = record.get("component", "").lower()
            if comp in query_lower:
                score += 10
                matched.append("component")

            # Check symptoms
            symptoms = record.get("symptoms", "").lower()
            for term in query_terms:
                if term in symptoms:
                    score += 3
                    matched.append("symptoms")
                    break

            # Check error_signature
            error = record.get("error_signature", "").lower()
            for term in query_terms:
                if term in error:
                    score += 4
                    matched.append("error_signature")
                    break

            # Check keywords
            keywords = [k.lower() for k in record.get("match_keywords", [])]
            for term in query_terms:
                if any(term in k for k in keywords):
                    score += 2
                    matched.append("keywords")
                    break

            # Check root_cause / resolution
            for field in ["root_cause", "resolution_steps"]:
                val = record.get(field, "")
                if isinstance(val, list):
                    val = " ".join(val)
                val = val.lower()
                for term in query_terms:
                    if term in val:
                        score += 2
                        matched.append(field)
                        break

            if score > 0:
                scored.append({"record": record, "keyword_score": score, "matched_fields": list(set(matched))})

        scored.sort(key=lambda x: x["keyword_score"], reverse=True)
        return scored[:top_k]

    def search(self, query: str, record_types: List[str] = None, top_k: int = 10) -> SearchResponse:
        """
        Perform AI-enhanced search across all record types.
        """
        if record_types is None:
            record_types = ["cases", "bugs", "playbooks"]

        # Collect all records with type info
        all_records = []
        for rtype in record_types:
            records = getattr(self, rtype, [])
            for r in records:
                r_copy = r.copy()
                r_copy["_record_type"] = rtype
                all_records.append(r_copy)

        # Keyword pre-filter
        candidates = self._keyword_search(query, all_records, top_k=30)

        if not candidates:
            return SearchResponse(
                query=query,
                results=[],
                total_found=0,
                ai_summary="No matching records found.",
                suggestions=["Try different keywords", "Check component names"]
            )

        # AI re-ranking (if available)
        ai_results = self._ai_rerank(query, candidates)

        # Build final results
        results = []
        for ai_result in ai_results[:top_k]:
            idx = ai_result["index"]
            if idx < len(candidates):
                cand = candidates[idx]
                results.append(SearchResult(
                    record=cand["record"],
                    score=ai_result["score"],
                    matched_fields=cand["matched_fields"],
                    reasoning=ai_result["reasoning"]
                ))

        # Generate summary
        summary = ai_results[0].get("summary", "Search completed.") if ai_results else "Search completed."
        suggestions = ai_results[0].get("suggestions", []) if ai_results else []

        return SearchResponse(
            query=query,
            results=results,
            total_found=len(candidates),
            ai_summary=summary,
            suggestions=suggestions[:3]
        )

    def _ai_rerank(self, query: str, candidates: List[Dict]) -> List[Dict]:
        """Use AI to re-rank and reason about candidates."""

        if not self.client:
            # Fallback: use keyword scores
            return [
                {"index": i, "score": c["keyword_score"] / 20.0, "reasoning": f"Keyword match on {', '.join(c['matched_fields'])}"}
                for i, c in enumerate(candidates)
            ]

        # Prepare candidate summaries for AI
        candidate_summaries = []
        for i, c in enumerate(candidates):
            r = c["record"]
            candidate_summaries.append(
                f"{i}. [{r.get('_record_type', 'unknown')}] {r.get('component', 'N/A')} - "
                f"{r.get('symptoms', r.get('title', 'No title'))[:150]}"
            )

        messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "user", "content": f"Query: {query}\n\nCandidates:\n" + "\n".join(candidate_summaries)}
        ]

        try:
            response = self.client.complete(messages, temperature=0.1)
            parsed = json.loads(response)
            return parsed.get("ranked_results", [])
        except Exception as e:
            logger.warning(f"AI rerank failed: {e}")
            # Fallback
            return [
                {"index": i, "score": c["keyword_score"] / 20.0, "reasoning": f"Keyword match on {', '.join(c['matched_fields'])}"}
                for i, c in enumerate(candidates)
            ]

    def close(self):
        if self.client:
            self.client.close()


# ============================================================
# CLI INTERFACE
# ============================================================

def format_result(result: SearchResult, idx: int) -> str:
    """Format a search result for display."""
    r = result.record
    lines = [
        f"\n{'='*60}",
        f"#{idx+1}  Score: {result.score:.2f}  Type: {r.get('_record_type', 'unknown').upper()}",
        f"{'='*60}",
        f"ID: {r.get('case_id', r.get('bug_id', r.get('playbook_id', 'N/A')))}",
        f"Component: {r.get('component', 'N/A')}",
        f"Severity: {r.get('severity', r.get('priority', 'N/A'))}",
        f"Status: {r.get('status', r.get('verification_status', 'N/A'))}",
        f"Owner: {r.get('owner', 'N/A')}  Team: {r.get('assigned_team', 'N/A')}",
        f"Matched: {', '.join(result.matched_fields)}",
        f"Reasoning: {result.reasoning}",
    ]

    # Add key fields based on type
    if "symptoms" in r:
        lines.append(f"Symptoms: {r['symptoms'][:200]}...")
    if "error_signature" in r:
        lines.append(f"Error: {r['error_signature'][:200]}")
    if "resolution_steps" in r:
        steps = r["resolution_steps"]
        if isinstance(steps, list):
            lines.append(f"Resolution: {'; '.join(steps[:2])}...")

    return "\n".join(lines)


def main():
    import sys

    if len(sys.argv) < 2:
        print("Usage: python search_engine.py \"your search query\"")
        print("Example: python search_engine.py \"gateway timeout batch\"")
        return

    query = " ".join(sys.argv[1:])

    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        print("⚠️  GROQ_API_KEY not set. Using keyword-only search.")
        print("   Set it with: $env:GROQ_API_KEY='your-key'")

    engine = AISearchEngine(api_key)

    try:
        response = engine.search(query)

        print(f"\n🔍 Search: \"{query}\"")
        print(f"Found {response.total_found} candidates, showing top {len(response.results)}")
        print(f"\n📋 Summary: {response.ai_summary}")

        for i, result in enumerate(response.results):
            print(format_result(result, i))

        if response.suggestions:
            print(f"\n💡 Suggested follow-ups:")
            for s in response.suggestions:
                print(f"   - {s}")

    finally:
        engine.close()


if __name__ == "__main__":
    main()