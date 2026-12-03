# Retrieval Engine - Multi-source search across cases, bugs, and playbooks

import json
import os
from typing import List, Dict, Any, Set, Optional


class RetrievalEngine:
    """Searches across four knowledge sources: historical cases, open cases, bugs, playbooks."""

    SOURCES = ["cases", "bugs", "playbooks", "open_cases"]

    def __init__(self):
        self.cases: List[Dict] = []        # resolved historical cases
        self.open_cases: List[Dict] = []   # currently open cases
        self.bugs: List[Dict] = []         # engineering bug records
        self.playbooks: List[Dict] = []    # troubleshooting playbooks
        self.version_index: Dict[str, List[tuple]] = {}   # version -> [(source, item)]
        self.component_index: Dict[str, List[tuple]] = {}  # component -> [(source, item)]

    # ------------------------------------------------------------------ #
    # Data loading & indexing
    # ------------------------------------------------------------------ #
    def load_data(self, cases: Optional[List[Dict]] = None, bugs: Optional[List[Dict]] = None,
                  playbooks: Optional[List[Dict]] = None, open_cases_data: Optional[List[Dict]] = None):
        """Load the four knowledge sources. open_cases_data defaults to derived from cases."""
        if cases is not None:
            # Partition: the "cases" bucket holds RESOLVED historical cases only;
            # open/in-progress cases belong to the "open_cases" bucket. Indexing the
            # same record in both buckets would produce duplicate precedent cards.
            OPEN_STATUSES = ("open", "active", "in_progress")
            self.cases = [c for c in cases if c.get("status") not in OPEN_STATUSES]
            derived_open = [c for c in cases if c.get("status") in OPEN_STATUSES]
        else:
            derived_open = []
        if bugs is not None:
            self.bugs = bugs
        if playbooks is not None:
            self.playbooks = playbooks
        if open_cases_data is not None:
            # merge provided open cases with derived ones, dedup by identity
            self.open_cases = []
            seen = set()
            for c in list(open_cases_data) + derived_open:
                if id(c) not in seen:
                    seen.add(id(c))
                    self.open_cases.append(c)
        else:
            self.open_cases = derived_open

        self._build_indexes()

    def load_from_files(self, data_dir: str):
        """Convenience loader: reads cases.json / bugs.json / playbooks.json from a directory."""
        paths = {
            "cases": os.path.join(data_dir, "cases.json"),
            "bugs": os.path.join(data_dir, "bugs.json"),
            "playbooks": os.path.join(data_dir, "playbooks.json"),
        }
        loaded = {}
        for name, path in paths.items():
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    loaded[name] = json.load(f)
            else:
                loaded[name] = []
        self.load_data(cases=loaded["cases"], bugs=loaded["bugs"],
                       playbooks=loaded["playbooks"])

    def _build_indexes(self):
        """Build version and component indexes mapping to (source, item) tuples."""
        self.version_index = {}
        self.component_index = {}

        source_map = {
            "cases": self.cases,
            "bugs": self.bugs,
            "playbooks": self.playbooks,
            "open_cases": self.open_cases,
        }
        for source, items in source_map.items():
            for item in items:
                version = (item.get("product_version") or "").strip()
                component = (item.get("component") or "").strip().lower()
                if version:
                    self.version_index.setdefault(version, []).append((source, item))
                if component:
                    self.component_index.setdefault(component, []).append((source, item))

    # ------------------------------------------------------------------ #
    # Search
    # ------------------------------------------------------------------ #
    def search_by_keywords(self, keywords: List[str], top_n: int = 20) -> Dict[str, List[Dict]]:
        """Score every record in every source against the keyword list."""
        if not keywords:
            return {s: [] for s in self.SOURCES}

        keywords_set = {kw.lower().strip() for kw in keywords if kw and kw.strip()}
        if not keywords_set:
            return {s: [] for s in self.SOURCES}

        results: Dict[str, List[tuple]] = {s: [] for s in self.SOURCES}
        source_map = {
            "cases": self.cases,
            "bugs": self.bugs,
            "playbooks": self.playbooks,
            "open_cases": self.open_cases,
        }
        for source, items in source_map.items():
            scored = []
            for item in items:
                score = self._calculate_keyword_score(item, keywords_set)
                if score > 0:
                    scored.append((score, item))
            scored.sort(key=lambda x: x[0], reverse=True)
            results[source] = [item for _, item in scored[:top_n]]

        return results

    def search_by_version(self, version: str) -> Dict[str, List[Dict]]:
        """Return all items whose version matches (exact, or same minor family)."""
        results: Dict[str, List[Dict]] = {s: [] for s in self.SOURCES}
        if not version:
            return results
        v = version.strip().lower()

        for indexed_v, entries in self.version_index.items():
            iv = indexed_v.lower()
            # exact match or same minor family (v4.2 vs v4.2.1)
            if iv == v or iv.startswith(v + ".") or v.startswith(iv + "."):
                for source, item in entries:
                    if item not in results[source]:
                        results[source].append(item)
        return results

    def search_by_component(self, component: str) -> Dict[str, List[Dict]]:
        """Return all items whose component matches (exact or substring)."""
        results: Dict[str, List[Dict]] = {s: [] for s in self.SOURCES}
        if not component:
            return results
        c = component.strip().lower()

        for indexed_c, entries in self.component_index.items():
            if c == indexed_c or c in indexed_c or indexed_c in c:
                for source, item in entries:
                    if item not in results[source]:
                        results[source].append(item)
        return results

    def get_active_cases(self) -> List[Dict]:
        """All currently open cases and in-flight bugs (for concurrent-incident detection)."""
        active: List[Dict] = []
        for case in self.open_cases:
            if case.get("status") in ("open", "active", "in_progress"):
                active.append(case)
        for case in self.cases:
            if case.get("status") in ("open", "active", "in_progress") and case not in active:
                active.append(case)
        return active

    def get_active_bugs(self) -> List[Dict]:
        """Bugs that are not closed - i.e. fix in progress / open."""
        return [b for b in self.bugs if b.get("status") not in ("closed", "resolved", "done")]

    def get_all_results(self) -> Dict[str, List[Dict]]:
        return {
            "cases": self.cases,
            "bugs": self.bugs,
            "playbooks": self.playbooks,
            "open_cases": self.open_cases,
        }

    # ------------------------------------------------------------------ #
    # Scoring helper
    # ------------------------------------------------------------------ #
    def _calculate_keyword_score(self, record: Dict, keywords: Set[str]) -> int:
        """Count keyword overlap between a record's searchable text and the query keywords."""
        searchable: Set[str] = set()

        # Structured keyword field (highest value)
        for kw in record.get("match_keywords", []) or []:
            searchable.add(str(kw).lower())
            # Multi-word keywords also contribute their parts
            for part in str(kw).lower().split():
                searchable.add(part)

        # Free-text fields
        for field in ("symptoms", "error_signature", "error_signatures",
                      "root_cause", "summary", "title", "component",
                      "product_version"):
            val = record.get(field, "")
            if not val:
                continue
            if isinstance(val, list):
                text = " ".join(str(v) for v in val)
            else:
                text = str(val)
            for token in re_tokenize(text):
                searchable.add(token)

        # Actions / resolution steps
        for field in ("resolution_steps", "actions"):
            for step in record.get(field, []) or []:
                for token in re_tokenize(str(step)):
                    searchable.add(token)

        return len(keywords & searchable)


def re_tokenize(text: str) -> Set[str]:
    """Lowercase word-token extraction (tokens of length >= 3)."""
    import re
    return {t for t in re.findall(r"\b[a-z][a-z0-9_]{2,}\b", text.lower()) if len(t) >= 3}
