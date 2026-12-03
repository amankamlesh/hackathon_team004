# Retrieval Engine - Multi-source search across cases, bugs, and playbooks

import json
import os
import re
from taxonomy import normalize_component
from typing import List, Dict, Any, Set, Optional
from datetime import datetime, timedelta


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
        self.owner_index: Dict[str, List[tuple]] = {}     # owner -> [(source, item)]
        self.customer_index: Dict[str, List[tuple]] = {}  # customer -> [(source, item)]
        self.severity_index: Dict[str, List[tuple]] = {}  # severity -> [(source, item)]
        self.tag_index: Dict[str, List[tuple]] = {}       # tag -> [(source, item)]
        self.date_index: Dict[str, List[tuple]] = {}      # YYYY-MM -> [(source, item)]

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
            OPEN_STATUSES = ("open", "active", "in_progress", "escalated", "on_hold")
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
                if c.get("case_id", id(c)) not in seen:
                    seen.add(c.get("case_id", id(c)))
                    self.open_cases.append(c)
        else:
            self.open_cases = derived_open

        active_ids = {c.get("case_id") for c in self.open_cases}
        self.cases = [c for c in self.cases if c.get("case_id") not in active_ids]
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
        self.owner_index = {}
        self.customer_index = {}
        self.severity_index = {}
        self.tag_index = {}
        self.date_index = {}

        source_map = {
            "cases": self.cases,
            "bugs": self.bugs,
            "playbooks": self.playbooks,
            "open_cases": self.open_cases,
        }
        for source, items in source_map.items():
            for item in items:
                version = (item.get("product_version") or "").strip()
                component = normalize_component(item.get("component"))
                owner = (item.get("owner") or "").strip().lower()
                customer = (item.get("customer") or "").strip().lower()
                severity = (item.get("severity") or "").strip().upper()
                tags = item.get("tags", []) or []
                created_date = item.get("created_date", "")

                if version:
                    self.version_index.setdefault(version, []).append((source, item))
                if component:
                    self.component_index.setdefault(component, []).append((source, item))
                if owner:
                    self.owner_index.setdefault(owner, []).append((source, item))
                if customer:
                    self.customer_index.setdefault(customer, []).append((source, item))
                if severity:
                    self.severity_index.setdefault(severity, []).append((source, item))
                for tag in tags:
                    if tag:
                        self.tag_index.setdefault(tag.lower(), []).append((source, item))
                if created_date:
                    # Index by year-month for time-range queries
                    try:
                        ym = created_date[:7]  # YYYY-MM
                        self.date_index.setdefault(ym, []).append((source, item))
                    except:
                        pass

    # ------------------------------------------------------------------ #
    # Search
    # ------------------------------------------------------------------ #
    def search_records(self, query: str) -> List[Dict]:
        """Search every public field, including nested values, across all sources.

        All query terms must occur. Complete ID matches are presented first.
        This is a record lookup, independent of triage confidence thresholds.
        """
        terms = re.findall(r'[\w]+(?:[-.][\w]+)*', query.casefold())
        if not terms:
            return []

        def values(value):
            if isinstance(value, dict):
                return ' '.join(values(v) for k, v in value.items() if not k.startswith('_'))
            if isinstance(value, (list, tuple)):
                return ' '.join(values(v) for v in value)
            return '' if value is None else str(value)

        matches = []
        for source, records in self.get_all_results().items():
            for record in records:
                fields = {key: values(value).casefold() for key, value in record.items() if not key.startswith('_')}
                combined = ' '.join(fields.values())
                if not all(re.search(r'(?<![\w-])' + re.escape(term) + r'(?![\w-])', combined) for term in terms):
                    continue
                record_id = record.get('case_id') or record.get('bug_id') or record.get('playbook_id')
                matches.append({'source': source, 'record_id': record_id, 'record': record,
                                'matched_fields': [key for key, value in fields.items() if any(term in value for term in terms)],
                                'exact_id_match': str(record_id).casefold() in terms})
        return sorted(matches, key=lambda match: (not match['exact_id_match'], str(match['record_id'])))

    def search_by_record_id(self, text: str) -> Dict[str, List[Dict]]:
        """Look up complete IDs and explicit case links without inferring relevance."""
        results = {source: [] for source in self.SOURCES}
        linked_cases = set()
        for source, items in self.get_all_results().items():
            for item in items:
                record_id = item.get('case_id') or item.get('bug_id') or item.get('playbook_id')
                if record_id and re.search(r'(?<![\w-])' + re.escape(record_id) + r'(?![\w-])', text, re.I):
                    results[source].append(dict(item, _exact_id_match=True))
                    linked_cases.update(item.get('affected_cases') or [])
                    linked_cases.update(item.get('applicable_cases') or [])
                    # Also follow linked_bugs and linked_playbooks
                    linked_cases.update(item.get('linked_bugs') or [])
                    linked_cases.update(item.get('linked_playbooks') or [])
        for source in ('cases', 'open_cases'):
            present = {item['case_id'] for item in results[source]}
            for item in getattr(self, source):
                if item.get('case_id') in linked_cases and item['case_id'] not in present:
                    results[source].append(dict(item, _linked_id_match=True))
        return results

    def search_by_keywords(self, keywords: List[str], top_n: Optional[int] = 20) -> Dict[str, List[Dict]]:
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
        v = version.strip().lower().lstrip("v")

        for indexed_v, entries in self.version_index.items():
            iv = indexed_v.lower().lstrip("v")
            # exact match or same minor family (v4.2 vs v4.2.1)
            if iv == v or iv.startswith(v + ".") or v.startswith(iv + "."):
                for source, item in entries:
                    if item not in results[source]:
                        results[source].append(item)
        return results

    def search_by_version_range(self, min_version: str = None, max_version: str = None) -> Dict[str, List[Dict]]:
        """Return all items whose version falls within the specified range."""
        results: Dict[str, List[Dict]] = {s: [] for s in self.SOURCES}
        if not min_version and not max_version:
            return results

        def version_key(v):
            """Convert version string to comparable tuple."""
            v = v.strip().lower().lstrip("v")
            parts = []
            for part in v.split('.'):
                try:
                    parts.append(int(part))
                except:
                    parts.append(0)
            return tuple(parts)

        min_key = version_key(min_version) if min_version else (0,)
        max_key = version_key(max_version) if max_version else (999, 999, 999)

        for indexed_v, entries in self.version_index.items():
            iv_key = version_key(indexed_v)
            if min_key <= iv_key <= max_key:
                for source, item in entries:
                    if item not in results[source]:
                        results[source].append(item)
        return results

    def search_by_component(self, component: str) -> Dict[str, List[Dict]]:
        """Return all items whose component matches (exact or substring)."""
        results: Dict[str, List[Dict]] = {s: [] for s in self.SOURCES}
        if not component:
            return results
        c = normalize_component(component)

        for indexed_c, entries in self.component_index.items():
            if c == indexed_c or c in indexed_c or indexed_c in c:
                for source, item in entries:
                    if item not in results[source]:
                        results[source].append(item)
        return results

    def search_by_owner(self, owner: str) -> Dict[str, List[Dict]]:
        """Return all items owned by the specified owner."""
        results: Dict[str, List[Dict]] = {s: [] for s in self.SOURCES}
        if not owner:
            return results
        o = owner.strip().lower()
        for indexed_o, entries in self.owner_index.items():
            if o == indexed_o or o in indexed_o or indexed_o in o:
                for source, item in entries:
                    if item not in results[source]:
                        results[source].append(item)
        return results

    def search_by_customer(self, customer: str) -> Dict[str, List[Dict]]:
        """Return all items for the specified customer."""
        results: Dict[str, List[Dict]] = {s: [] for s in self.SOURCES}
        if not customer:
            return results
        c = customer.strip().lower()
        for indexed_c, entries in self.customer_index.items():
            if c == indexed_c or c in indexed_c or indexed_c in c:
                for source, item in entries:
                    if item not in results[source]:
                        results[source].append(item)
        return results

    def search_by_severity(self, severity: str) -> Dict[str, List[Dict]]:
        """Return all items with the specified severity."""
        results: Dict[str, List[Dict]] = {s: [] for s in self.SOURCES}
        if not severity:
            return results
        s = severity.strip().upper()
        if s in self.severity_index:
            for source, item in self.severity_index[s]:
                if item not in results[source]:
                    results[source].append(item)
        return results

    def search_by_tag(self, tag: str) -> Dict[str, List[Dict]]:
        """Return all items with the specified tag."""
        results: Dict[str, List[Dict]] = {s: [] for s in self.SOURCES}
        if not tag:
            return results
        t = tag.strip().lower()
        for indexed_t, entries in self.tag_index.items():
            if t == indexed_t or t in indexed_t or indexed_t in t:
                for source, item in entries:
                    if item not in results[source]:
                        results[source].append(item)
        return results

    def search_by_date_range(self, start_date: str = None, end_date: str = None) -> Dict[str, List[Dict]]:
        """Return all items created within the date range (YYYY-MM format)."""
        results: Dict[str, List[Dict]] = {s: [] for s in self.SOURCES}
        if not start_date and not end_date:
            return results

        def date_key(d):
            return d.strip() if d else ""

        start = date_key(start_date) if start_date else "0000-00"
        end = date_key(end_date) if end_date else "9999-99"

        for indexed_d, entries in self.date_index.items():
            if start <= indexed_d <= end:
                for source, item in entries:
                    if item not in results[source]:
                        results[source].append(item)
        return results

    def search_by_root_cause_category(self, category: str) -> Dict[str, List[Dict]]:
        """Return all items with the specified root cause category."""
        results: Dict[str, List[Dict]] = {s: [] for s in self.SOURCES}
        if not category:
            return results
        cat = category.strip().lower()
        source_map = {
            "cases": self.cases,
            "bugs": self.bugs,
            "playbooks": self.playbooks,
            "open_cases": self.open_cases,
        }
        for source, items in source_map.items():
            for item in items:
                if cat == (item.get("root_cause_category", "")).strip().lower():
                    if item not in results[source]:
                        results[source].append(item)
        return results

    def search_by_fix_version(self, fix_version: str) -> Dict[str, List[Dict]]:
        """Return all bugs with the specified fix version."""
        results: Dict[str, List[Dict]] = {s: [] for s in self.SOURCES}
        if not fix_version:
            return results
        fv = fix_version.strip().lower().lstrip("v")
        for bug in self.bugs:
            bug_fv = (bug.get("fix_version") or "").strip().lower().lstrip("v")
            if bug_fv == fv or bug_fv.startswith(fv + ".") or fv.startswith(bug_fv + "."):
                if bug not in results["bugs"]:
                    results["bugs"].append(bug)
        return results

    def search_by_purpose_category(self, purpose: str = None, category: str = None) -> Dict[str, List[Dict]]:
        """Return playbooks matching purpose and/or category."""
        results: Dict[str, List[Dict]] = {s: [] for s in self.SOURCES}
        if not purpose and not category:
            return results
        for pb in self.playbooks:
            if purpose and purpose.strip().lower() != (pb.get("purpose") or "").strip().lower():
                continue
            if category and category.strip().lower() != (pb.get("category") or "").strip().lower():
                continue
            if pb not in results["playbooks"]:
                results["playbooks"].append(pb)
        return results

    def get_active_cases(self) -> List[Dict]:
        """All currently open cases and in-flight bugs (for concurrent-incident detection)."""
        active: List[Dict] = []
        for case in self.open_cases:
            if case.get("status") in ("open", "active", "in_progress", "escalated", "on_hold"):
                active.append(case)
        for case in self.cases:
            if case.get("status") in ("open", "active", "in_progress", "escalated", "on_hold") and case not in active:
                active.append(case)
        return active

    def get_active_bugs(self) -> List[Dict]:
        """Bugs that are not closed - i.e. fix in progress / open."""
        return [b for b in self.bugs if b.get("status") not in ("closed", "resolved", "done", "wont_fix")]

    def get_all_results(self) -> Dict[str, List[Dict]]:
        return {
            "cases": self.cases,
            "bugs": self.bugs,
            "playbooks": self.playbooks,
            "open_cases": self.open_cases,
        }

    def get_stats(self) -> Dict[str, Any]:
        """Return statistics about the loaded data."""
        all_records = self.cases + self.bugs + self.playbooks + self.open_cases
        versions = set()
        components = set()
        owners = set()
        customers = set()
        severities = set()
        tags = set()

        for r in all_records:
            if r.get("product_version"):
                versions.add(r["product_version"])
            if r.get("component"):
                components.add(r["component"])
            if r.get("owner"):
                owners.add(r["owner"])
            if r.get("customer"):
                customers.add(r["customer"])
            if r.get("severity"):
                severities.add(r["severity"])
            for t in r.get("tags", []) or []:
                tags.add(t)

        return {
            "total_records": len(all_records),
            "cases": len(self.cases),
            "open_cases": len(self.open_cases),
            "bugs": len(self.bugs),
            "playbooks": len(self.playbooks),
            "unique_versions": len(versions),
            "unique_components": len(components),
            "unique_owners": len(owners),
            "unique_customers": len(customers),
            "severities": sorted(severities),
            "tags": sorted(tags),
            "versions": sorted(versions),
            "components": sorted(components),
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
                      "product_version", "owner", "customer", "environment",
                      "deployment_type", "impact", "root_cause_category"):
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

        # Extended fields for playbooks
        if record.get("purpose"):
            for token in re_tokenize(str(record.get("purpose", ""))):
                searchable.add(token)
        if record.get("category"):
            for token in re_tokenize(str(record.get("category", ""))):
                searchable.add(token)

        return len(keywords & searchable)


def re_tokenize(text: str) -> Set[str]:
    """Lowercase word-token extraction (tokens of length >= 3)."""
    import re
    return {t for t in re.findall(r"\b[a-z][a-z0-9_]{2,}\b", text.lower()) if len(t) >= 3}
