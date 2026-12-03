# Case Intelligence & Precedent Finder

An explainable support-triage assistant for Technical Support Representatives (TSRs), built with Python and Streamlit. It matches customer problem statements against historical cases, active incidents, known bugs, and troubleshooting playbooks.

## Features

- Extracts diagnostic signals: software version, component, symptoms, and keywords
- Searches four knowledge sources and ranks matching evidence
- Produces grounded precedent cards with source citations and documented next steps
- Flags concurrent incidents, version mismatches, weak evidence, and novel issues
- Includes demonstration datasets, a synthetic data generator, and acceptance tests

## Quick start

Requires Python 3.12 or a compatible Python 3 installation.

```bash
python -m pip install -r requirements.txt
python -m streamlit run app/main.py
```

Open the local URL displayed by Streamlit (usually http://localhost:8501).

Run the tests:

```bash
python tests/run_tests.py
```

## Project layout

- `app/main.py` — Streamlit interface
- `src/signal_extraction.py` — extraction of ticket signals
- `src/retrieval.py` — multi-source retrieval
- `src/ranking.py` — relevance scoring
- `src/synthesis.py` — grounded recommendations
- `src/triage_service.py` — pipeline orchestration
- `data/` — sample JSON datasets
- `scripts/generate_data.py` — deterministic synthetic data generation
- `tests/` — acceptance checks and coverage matrix
- `docs/project_brief.md` — original design and development notes (personal local paths redacted)

## Test status on import

The original files from Google Drive produced **27 passing and 12 failing checks** when run as-is. The import preserves the original implementation; failures were not silently modified. Review test output and fix the underlying issues before relying on the app in production.

## Notes

This repository was imported from a shared Google Drive folder. Python cache files were intentionally omitted. The JSON datasets are demonstration data; do not commit real support/customer data without permission and appropriate privacy review.
