# Case Intelligence & Precedent Finder

A local support assistant with one input for IDs, record details, and customer problems. It searches resolved cases, active cases, bugs, and playbooks, and shows source-backed evidence. No external accounts, hosted APIs, model downloads, or ticketing applications are required.

## Run

Use Python 3.12. Create an isolated environment on a new machine:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\scripts\start.ps1
```

Open http://127.0.0.1:8501. The current workstation's `.venv` reuses installed packages and supplies a compatible FastAPI locally; global packages were not replaced. Use this environment rather than the workstation's older global FastAPI.

The UI initially imports the supplied JSON demonstration data into the `demo` team of `data/triage.db` if that team is empty. Thereafter, both UI and API use SQLite. Editing JSON no longer changes an initialized database: use the admin JSON import panel or the explicit migration command below. The sidebar displays the database path and active team.

Try `CASE-8934`, `BUG-3312`, `PB-515`, `pool_size`, or a full symptom description. Exact IDs are labeled **Exact ID match**; symptom matching uses a **Relevance score**, not a fix-success probability. ID-only requests do not display a novel-issue warning. Each result includes source details, cited claims, documented actions, and a ticket-versus-record comparison.

## Groq AI search

Set the server process environment before launching Streamlit or the React/FastAPI stack.

```powershell
$env:GROQ_API_KEY = '<your Groq API key>'
# Optional model override. The default is openai/gpt-oss-20b.
$env:GROQ_MODEL = 'openai/gpt-oss-20b'
```

Enable **Use Groq AI search** before submitting a query, or send `"ai_search": true` in `POST /triage`. The request to Groq includes a bounded query, product context, and excerpts from filtered results belonging to the authenticated team. Use it with data you can share with Groq. Keep the API key on the server.

Groq selects evidence IDs. The server validates the selection and displays original excerpts with record and field citations. The evidence panel presents related records for review and leaves the existing triage assessment in place. Exact-ID searches use the local index. Missing configuration, insufficient evidence, malformed responses, and provider errors leave local search results available.

Search for `all cases`, `all bugs`, `all playbooks`, or `all records` to open a filtered catalog and download the matching raw records as JSON. Catalog queries use the team database directly. Symptom and field searches list all retrieved matches alongside the shorter precedent analysis.

Before calling Groq, AI search checks individual excerpts for substantive shared terms or the requested error signature and excludes records with explicit component or version-family conflicts. Generic words and negated mentions do not count as evidence. Both interfaces show an insufficient-evidence message when the check fails or Groq abstains. Local search remains available for broader exploration.

## Implemented offline features

- Exact-ID lookup and explicit case links; all-field record search, including nested values.
- Keyword and sparse TF-IDF vector candidate retrieval with reciprocal-rank fusion and a small synonym vocabulary. Index artifacts are persisted per team and fingerprinted against record contents. This is not neural embedding search or an approximate-nearest-neighbor index.
- Configurable ranking weights, per-source age decay and component routing in `config.json`. The reproducible reference date defaults to 2026-12-03; update it for your deployment.
- Diagnostic-only, verification, weak-evidence and version-drift guardrails; duplicate prevention.
- Extractive field-cited summaries and deterministic claim validation. No LLM calls and no generated root causes or actions.
- Shared team-scoped SQLite storage, atomic validated batch upserts, source-link auditing and explicit JSON migration. Stored records remain JSON payloads inside SQL tables; this is not a fully normalized relational domain model.
- Shared runtime cache keyed by team, database, data/config/model fingerprint and query context. Data changes invalidate relevant artifacts. Structured timing/cache logs omit query text.
- Access-token authentication and admin/viewer roles for both console and API; local demo mode when the console has no keys configured. The API always requires a key.
- Persistent team history, feedback, JSON/text/email-draft downloads and a copyable report. Downloading an email draft never sends email.
- Admin JSON imports and playbook editing, with an explicit approval checkbox. Knowledge-gap clusters create draft playbooks with no invented steps for human review.
- A local feedback-trained logistic relevance model. Training requires at least 20 distinct query/record labels over 5 queries, both outcomes in training and query-held-out evaluation, and a better held-out Brier score than the constant baseline before activation. Guardrail scores and verification status remain unchanged. No model is activated from synthetic examples or the demo fixtures.
- Potential incident groups based on symptom overlap, component and version; rule-based severity hints and configured routing; SLA deadline status for records with timezone-aware `sla_due_at`. These are explainable rules, not validated severity or breach-probability models.
- Golden evaluation with precision@5 and MRR, plus acceptance, unit, API and Streamlit tests.

## Authentication and API

Set `TRIAGE_DATABASE` to an absolute SQLite path to override the default. Set `TRIAGE_CONFIG` to a configuration file path if needed.

`TRIAGE_API_KEYS` is a JSON object mapping secret tokens to identities, for example the following **shape** (replace placeholders in your environment, not source control):

```json
{"<admin-secret>": {"team": "support", "role": "admin"}, "<viewer-secret>": {"team": "support", "role": "viewer"}}
```

The console accepts the token in its password field. API calls use `Authorization: Bearer <token>`. Team identity comes from the token, never the request body. Configured teams start empty until imported. UI demo mode is for localhost use; configure keys before sharing the service. Tokens are static environment configuration, not a user-management/SSO system.

```powershell
.\.venv\Scripts\python.exe scripts/migrate_storage.py --team support --database data/triage.db
.\.venv\Scripts\python.exe -m uvicorn app.api:app --host 127.0.0.1 --port 8000
```

The migration upserts each source independently and preserves original JSON files. Repeat imports overwrite records with matching IDs; they do not delete other records. Back up the SQLite file before replacing curated records. API docs: http://127.0.0.1:8000/docs.

| Endpoint | Access | Purpose |
|---|---|---|
| GET `/health` | Public | Liveness |
| POST `/triage` | Viewer/admin | Query with optional version/component |
| GET `/history` | Viewer/admin | Team's latest 50 queries |
| POST `/feedback` | Viewer/admin | Record relevance or knowledge gap |
| PUT `/records/{source}` | Admin | Validated upsert for cases, bugs, playbooks |
| GET `/diagnostics` | Admin | Broken links, gap clusters, model status |
| POST `/train` | Admin | Train/evaluate local feedback model |

Records accept optional source fields; supplied status, verification, severity, dates and list fields are validated. Unknown extra fields remain searchable. Link audits report missing case references without silently creating records. Record bodies must never contain internal underscore-prefixed ranking fields.

## Verification

### Jury walkthrough

```mermaid
flowchart LR
    A[Resolved and open cases, bugs, playbooks] --> B[Team knowledge index]
    C[Ticket and editable diagnostic signals] --> D[Cross-source retrieval and version checks]
    B --> D
    D --> E[Relevance and resolution ranking]
    E --> F[Ranked matches, cited actions, and peer alerts]
    F --> G[TSR feedback and duplicate links]
```

The full matches list shows each record's documented symptoms, match confidence, and reasons such as shared terms, exact error signatures, component alignment, and version differences. Detailed precedent cards add verification, citations, and documented actions.

| Acceptance scenario | Demo query | What to show |
|---|---|---|
| Historical precedent and playbook | `Since upgrading our gateway nodes to v4.2, nightly batch syncs stall at 80% with a timeout warning.` | Compare the symptoms with CASE-8934 and BUG-3312. Open PB-109 and show its cited actions. |
| Concurrent incident | `Intermittent sync failures with connection reset on our gateway nodes.` | Open the peer alert and inspect the active case and any linked bug status. |
| Version drift and novel issue | `Completely novel storage anomaly on v5.0 with strange memory leaks.` | Show the version warning and novel-issue banner in local search, then enable Groq to demonstrate abstention when the scoped evidence is insufficient. |

The prototype uses bundled demonstration data and a team-scoped SQLite index. The coverage matrix and golden evaluation describe what the fixtures verify. They do not measure production triage time savings.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe scripts/check.py
```

This local command is suitable for an existing CI runner; no hosted CI service is configured. It runs 39 acceptance checks, the unit/integration suite, and the seven-query golden set. Tests use temporary databases and preserve your data.

The demo golden set recorded MRR of 0.917 and precision@5 of 0.267 across six positive queries. Precision@5 uses a fixed denominator of five even when a query has only one labeled relevant record. The fixtures do not establish production retrieval accuracy.

## Structure

| Path | Responsibility |
|---|---|
| `app/main.py` | Single-input Streamlit console and local admin tools |
| `app/api.py` | Authenticated team-scoped API |
| `src/runtime.py` | Shared query lifecycle, cache, history and learning |
| `src/triage_service.py` | Signal extraction, retrieval, ranking, synthesis |
| `src/local_search.py` | Persisted sparse vector index and synonym expansion |
| `src/storage.py`, `src/validation.py` | SQLite persistence and import contracts |
| `src/grounding.py` | Source-field claims, validation, export text |
| `src/learning.py`, `src/insights.py` | Feedback learner, gaps and operational rules |
| `config.json` | Weights, decay, routes and reference date |
| `tests/golden.json` | Labeled retrieval examples |

## Deliberately excluded / data-dependent

Jira, ServiceNow, Zendesk, Salesforce, external webhooks, Postgres service deployment, and external identity providers are not integrated. Docker packaging remains optional and requires Docker; it was not run for this work. Neural embeddings/FAISS/Chroma are not installed; the bundled local alternative is TF-IDF plus synonyms. The claim checker validates extractive field citations, not arbitrary LLM prose.

Real empirical accuracy, calibrated relevance estimates, learned severity and SLA breach probabilities require representative labeled outcomes. The local learner and evaluation workflow are available, but do not claim validated production performance. The supplied JSON contains demonstration data only. `prompt` is the original historical brief and is preserved; this README describes the current implementation.
