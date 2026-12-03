Here's the comprehensive, copy-paste-ready prompt. It captures the architecture, data contracts, scoring model, guardrails, test suite, current known defects, and the full upgrade roadmap:


````markdown
# PROJECT BRIEF: Case Intelligence & Precedent Finder (AI-Assisted Support Triage & Resolution)


You are continuing work on an existing, functioning Python project. Read this brief fully
before making changes. It documents the architecture, data contracts, scoring model,
anti-hallucination guardrails, test suite, current known defects, and the upgrade roadmap.


## 1. PURPOSE


A support-triage assistant for Technical Support Representatives (TSRs). Given a raw,
unstructured customer problem statement, the system:
1. Extracts structured diagnostic signals (version, component, symptoms, keywords).
2. Retrieves candidates across FOUR knowledge sources: resolved historical cases,
   active/open cases, engineering bug records, and troubleshooting playbooks.
3. Ranks them with a weighted composite score and synthesizes "precedent cards" —
   explainable, grounded recommendations traceable to source records.
4. Detects concurrent incidents (other TSRs already investigating the same issue).
5. Applies anti-hallucination guardrails: no invented root causes, no invented steps,
   version-drift warnings, and a novel-issue mode when nothing verified matches.


## 2. DIRECTORY STRUCTURE & ENVIRONMENT


    C:\Users\<USERNAME>\
    ├── src\
    │   ├── signal_extraction.py   # Stage 1: text → structured signals
    │   ├── retrieval.py           # Stage 2a: multi-source indexing + search
    │   ├── ranking.py             # Stage 2b/3: composite scoring engine
    │   ├── synthesis.py           # Stage 3: grounded precedent card generation
    │   └── triage_service.py      # Orchestrator + CLI demo + singleton factory
    ├── app\
    │   └── main.py                # Streamlit web UI
    ├── tests\
    │   ├── run_tests.py           # Acceptance suite (~39 checks: 3 scenarios + edge cases)
    │   └── coverage_matrix.md
    ├── scripts\
    │   └── generate_data.py       # Seeded synthetic data generator (canonical + bulk)
    └── data\
        ├── cases.json             # 102 records (2 canonical + 100 bulk)
        ├── bugs.json              # 101 records (1 canonical + 100 bulk)
        ├── playbooks.json         # 32 records (2 canonical + 30 bulk)
        └── feedback_log.jsonl     # Created at runtime by the UI feedback loop


Not a git repository. Windows 11, Git Bash shell.
Python 3.12 is at C:\Users\<USERNAME>\AppData\Local\Programs\Python\Python312\python.exe
(NOT on PATH — plain `python` triggers the Microsoft Store alias; always use the full
interpreter path). Streamlit 1.68.0 installed.


Run tests:  <full-python-path> tests/run_tests.py       (exit code = number of failures)
Run app:    <full-python-path> -m streamlit run app/main.py   (http://localhost:8501)


## 3. PIPELINE FLOW (TriageService.triage_problem)


    Input: problem_description, optional version, optional component


    STAGE 1 — SIGNAL EXTRACTION (signal_extraction.extract_signals)
      - Version via regex (r"\bv\d+\.\d+(\.\d+)?\b", "version X.Y"), normalized to "vX.Y"
      - Component via keyword list: gateway, auth, storage, batch worker,
        batch sync, export, sync
      - Symptoms via pattern list: stall / timeout / hang / failure / error / crash /
        corruption / memory leak / connection reset / data loss; sentence-level fallback
        if no pattern hits
      - Recent-change/environment patterns ("since upgrading...", "after yesterday's update")
      - match_keywords: top-15 non-stopword tokens (length ≥ 3)
      - detect_symptom_type() → timeout|stall|failure|hang|crash|corruption|leak|reset
      Explicit version/component arguments override extraction results.


    STAGE 2 — MULTI-SOURCE RETRIEVAL (retrieval.RetrievalEngine)
      - Four in-memory lists: cases, open_cases (derived from cases with status=="open"),
        bugs, playbooks. Two inverted indexes: version_index and component_index,
        each mapping key → list of (source_label, item_dict).
      - search_by_keywords: scores every record (hits across the match_keywords field +
        tokenized free-text fields + step/action text, tokens ≥ 3 chars), top 20 per source.
      - search_by_version: exact or same-minor-family match (v4.2 vs v4.2.1).
      - search_by_component: exact or substring match.
      - Results unioned and deduped per source by TriageService._merge (dedup key =
        case_id / bug_id / playbook_id).


    STAGE 3 — RANKING + SYNTHESIS
      ranking.RankingEngine.rank_all → ranked_cases, ranked_bugs, ranked_playbooks,
      ranked_open_cases; each item annotated with _rank_score and _score_breakdown.
      synthesis.SynthesisEngine.generate_precedent_cards → sorted cards (top 12),
      plus concurrent-incident alerts and the novel-issue flag in the result dict.


## 4. SCORING MODEL (ranking.py)


Sub-scores (0..max): version=30, component=20, keywords=25, recency=10, resolution=15.
Weights: version .35, component .20, keywords .25, recency .15, resolution .05 (sum 1.0).


  - Version: exact=30; same minor family (v4.2 vs v4.2.1)=20; adjacent minor=10; else 0.
    _norm_version coerces "4.2" → "v4.2" (case/whitespace tolerant).
  - Component: exact=20; substring or token overlap ("batch sync" vs batch_worker)=15.
  - Keywords: KEYWORD_MAX × (fraction of the ticket's signal keywords found in the record).
  - Recency: linear decay over 730 days from a fixed reference date (2026-12-03);
    unknown date = neutral 5.
  - Resolution/verification table: confirmed/approved/verified=15; fix_in_progress/
    active/open/in_progress=8; draft=3; anything else=1.


## 5. SYNTHESIS & GUARDRAILS (synthesis.py)


Confidence = min(100, round(rank_score × 4)), then guardrails:
  - Version mismatch (normalized compare, prefix-family aware) → cap at 50 so even the
    +5 verified bonus stays below the 60 "strong match" threshold.
  - Verified statuses (confirmed/approved/verified) get +5; draft caps at 40.
  - Keyword sub-score ≤ 2 → cap at 30 (weak-evidence guardrail).


Every card carries:
  - why_matched: GROUNDED reasons only — quotes the record's own symptoms / root-cause /
    title text, states version relationship, component relationship, keyword overlap,
    and category facts (bug status, linked case count, "OPEN case … concurrent incident").
  - key_differences: VERSION MISMATCH warnings (with obsolescence caveat), component
    deltas, unverified/draft warnings, symptom deltas.
  - next_steps: extracted ONLY from the record's resolution_steps (cases/bugs) or
    actions (playbooks). NEVER generated. Empty → UI shows an explicit
    "no steps in source — grounding rule" notice.
  - source_citation: {id, type, version, status, date}.
  - novelty_warning: rank evidence below thresholds → never presented as a fix.


Novel-issue rule (triage_service._is_novel_issue): True when NO card has both
confidence ≥ 60 AND verification_status in (confirmed, approved, verified). When True
the UI shows a "do not assume a root cause" banner.


Concurrent-incident detection: for each active case, overlap = ticket keywords ∩
(case match_keywords ∪ case symptom tokens). Alert when overlap ≥ 3, or same version
+ overlap ≥ 2. Payload: case_id, symptoms, version, component, opened, shared_signals,
severity, status.


## 6. DATA CONTRACT (data/*.json)


Case:    {case_id, status(resolved|open), severity(S1..S4), product_version, component,
          symptoms, error_signature, root_cause, resolution_steps[], match_keywords[],
          verification_status(confirmed|active), created_date}
Bug:     {bug_id, status(closed|fix_in_progress|open|resolved|under_investigation),
          product_version, component, symptoms, error_signature, root_cause,
          resolution_steps[], match_keywords[], verification_status, affected_cases[],
          created_date}
Playbook:{playbook_id, status(approved), product_version, component, title, summary,
          actions[], match_keywords[], verification_status, applicable_cases[],
          created_date}


scripts/generate_data.py (seed=42) ALWAYS emits five canonical records first —
CASE-8934 (resolved v4.2 gateway batch-stall), CASE-9055 (open v4.3 gateway
connection-reset peer case), BUG-3312 (closed v4.2 gateway thread-pool-exhaustion bug),
PB-109 (v4.2 gateway stall mitigation playbook), PB-515 (v5.0 storage novel-anomaly
diagnostic playbook) — because tests/run_tests.py and the UI demo scenarios reference
them BY ID. Then it appends 100 bulk cases (CASE-9101..9200), 100 bugs (BUG-3400+),
and 30 playbooks (PB-201+). DO NOT regenerate data without preserving the canonical
records — this exact mistake already happened once and broke 10 tests.


## 7. TEST SUITE (tests/run_tests.py)


check(name, condition, detail) harness; prints [PASS]/[FAIL]; exits with failure count.
  - Scenario 1 (historical precedent): v4.2 gateway batch stall → must surface
    CASE-8934, BUG-3312 (conf ≥ 40, grounded why + steps), PB-109 (steps must include
    the "pool_size" action), novel_issue == False.
  - Scenario 2 (concurrent incident): "Intermittent sync failures with connection reset
    on our gateway nodes." → alert must reference CASE-9055; CASE-9055 must also appear
    as an active-case card with unverified status; alert must include ≥ 2 shared signals.
  - Scenario 3 (guardrails): "Completely novel storage anomaly on v5.0 with strange
    memory leaks." → novel_issue True, all card confidences < 60, ≥ 2 VERSION MISMATCH
    warnings, PB-515 (diagnostic playbook) surfaced, every why_matched traceable.
  - Edge cases: empty input, whitespace-only, gibberish (must trigger novel guardrail),
    version passed as "4.2" without "v" prefix, very long input (500× repeat),
    unicode/emoji input.


## 8. CURRENT STATUS & KNOWN DEFECTS (as of 2026-12-03)


Latest test run: 37/39 passing. Two failures, both in Scenario 3:


  1. Novel-issue guardrail not ACTIVE; top cards reach 75–86 confidence.
     Root cause: canonical PB-515 is an EXACT v5.0/storage match with approved status —
     it legitimately scores 86, so the scenario is no longer "novel" under the current
     rule. Design tension: diagnostic playbooks SHOULD surface during novel issues (for
     data collection) but must NOT count as a "strong verified match" in
     _is_novel_issue. Fix direction: tier the rule — exclude diagnostic/data-collection
     playbooks from the strong-match check (or apply the novel threshold only to
     case/bug cards) while still surfacing PB-515 for data-collection guidance.


  2. Duplicate precedent cards (fully diagnosed, not yet fixed): open cases are
     double-indexed. RetrievalEngine._build_indexes indexes the SAME dict object under
     both ("cases", item) and ("open_cases", item) because open_cases is derived from
     cases. search_by_version / search_by_component then return the item into two
     different source buckets; _merge dedups only WITHIN each source; ranking and
     synthesis therefore emit the case twice (observed: CASE-9159 appearing as both a
     "Resolved Case" card and an "Active Case" card, with identical scores). Fix
     options: (a) skip status=="open" items when indexing the cases source, (b) dedup
     by record id ACROSS sources after retrieval, (c) make _merge/rank_all aware of
     cross-source identity. Option (a)+(c) combined is cleanest.


Also already fixed earlier: version-mismatch confidence cap tuned 55 → 50; test's
why_matched grounding check extended to accept "same version family" phrasing; the
regenerated data wiped canonical records → generator rewritten to always emit them.


## 9. STREAMLIT UI (app/main.py)


Wide layout; @st.cache_resource singleton service load (paths relative to the app file,
so the project is relocatable as a unit). Sidebar: 3-stage lifecycle explainer + 4
one-click demo tickets (the three test scenarios + an unrelated-ticket case). Main flow:
intake form (problem text + optional version/component) → Stage-1 signal metrics
(version, component, symptom type, counts) + raw-signal JSON expander → guardrail
banners (novel-issue warning; per-alert concurrent-incident errors) → five result tabs
(Resolved Cases / Known Bugs / Playbooks / Active Cases / All Ranked) rendering cards
with confidence color coding (🟢 ≥60, 🟡 ≥35, 🔴 <35), why-matched text, watch-outs,
numbered grounded next steps, citation line → TSR feedback radio (helpful / not helpful /
knowledge gap) appended to data/feedback_log.jsonl with timestamp, ticket snippet,
verdict, top card id, and card count.


## 10. FUTURE UPGRADE ROADMAP (priority order)


P0 — Correctness (do first):
  - Fix cross-source duplicate cards (Section 8, item 2).
  - Fix novel-issue tiering so diagnostic playbooks surface WITHOUT counting as
    verified strong matches (Section 8, item 1).
  - Confidence calibration: rank_score×4 is arbitrary; collect labeled outcomes and
    fit the mapping empirically.


P1 — Retrieval quality:
  - Semantic/hybrid search: add embeddings (sentence-transformers locally or an
    embeddings API) fused with the lexical score via reciprocal rank fusion; keep the
    explainable lexical breakdown as a component so why_matched stays grounded.
  - Vector index (FAISS/Chroma) once the corpus exceeds a few thousand records;
    persist indexes instead of rebuilding per process.
  - Component taxonomy with aliases and normalization ("batch sync" → batch_worker),
    synonym expansion for symptom vocabulary.


P2 — LLM synthesis layer:
  - Replace template phrasing with an LLM (Claude API) composing the TSR-facing summary
    STRICTLY over retrieved card fields (RAG), with hard constraints: cite record IDs
    inline, refuse to state root causes absent from records, fall back to the current
    template output when groundedness validation fails.
  - Automated groundedness checker (every claim must resolve to source text) as a
    post-filter.


P3 — Learning & feedback:
  - Mine data/feedback_log.jsonl: learning-to-rank over the sub-scores; knowledge-gap
    clustering on "flag knowledge gap" verdicts to draft new playbook candidates for
    human approval.
  - Golden evaluation set with labeled relevant precedents per scenario; track
    precision@k / MRR in CI so ranking changes are regression-tested.


P4 — Platform:
  - Move storage from JSON files to SQLite (then Postgres) with real schemas and
    migration scripts; incremental ingestion connectors (Jira/ServiceNow/Zendesk/
    Salesforce) and webhook updates for bug status changes.
  - FastAPI service wrapping TriageService (the class is already UI-agnostic) so triage
    can be embedded in ticketing tools; keep Streamlit as the human console.
  - Docker packaging, config-driven weights (per-deployment tuning), structured
    logging/telemetry, result caching keyed on (problem, version, component).
  - UI: precedent-vs-ticket diff view, drill-down to raw records, export card to
    email/clipboard, admin curation panel for playbooks, auth + per-team data scoping,
    session history.


P5 — Advanced triage:
  - Open-case clustering into incidents (group CASE-9055-style peers automatically),
    severity prediction, team auto-routing from the component taxonomy, SLA-breach risk
    scoring, per-source time-decay tuning (bugs age differently than playbooks).


## 11. WORKING AGREEMENTS


  - Preserve the grounding rules: never let synthesis invent steps, causes, or facts not
    present in a retrieved record; every card must remain traceable via citation.
  - Keep tests/run_tests.py green (or explicitly justify updates) when touching
    ranking/synthesis/retrieval; the canonical records in generate_data.py are
    load-bearing for both tests and demos.
  - Use the full Python path (Section 2) for all commands on this machine.
  - Data file shapes are contracts — changing a field name requires synchronized updates
    in retrieval.py, ranking.py, synthesis.py, and generate_data.py.
````


Two accuracy notes: the "37/39 passing" status and the duplicate-card defect diagnosis reflect the last test run and debugging in this session — the main agent may have fixed or advanced past these by the time you use this prompt, so re-verify with a fresh test run. The fix directions in Section 8 are recommendations, not committed decisions.