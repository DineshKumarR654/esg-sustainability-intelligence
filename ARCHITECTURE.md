# Architecture and data model

## Runtime components

- `app/main.py`: FastAPI endpoints, upload validation, questionnaire handling and workflow API.
- `app/core.py`: file-format extraction, candidate metric parsing, metric alias mapping, conflict detection and the twelve-stage deterministic workflow.
- `app/store.py`: SQLite persistence for source text, evidence records, questions, workflow results and ordered agent events.
- `static/`: browser dashboard, CSS and JavaScript client.
- `tests/`: focused unit tests. No fixture corpus or accuracy ground truth is included.
- `infra/main.bicep`, `azure-pipelines.yml`: Azure App Service infrastructure and CI/CD pipeline.

## Workflow

1. Validate file extension/size and parse text with the appropriate library. PDF parsing extracts only the text layer; there is no OCR.
2. Pattern extraction recognizes a label, numeric value, optional unit and optional year on a line. Each candidate retains source filename, excerpt, line number and a provisional confidence score. That score is a heuristic, not calibrated probability.
3. A question is matched to canonical metric aliases and lexical overlap. The app returns the evidence snippet and mapping score; it does not synthesize facts from absent sources.
4. Different values for the same normalized metric, unit and year are grouped as conflicts. This check does not normalize all unit conversions or organizational boundaries.
5. Unmatched questions become `missing_disclosure`, not a finding of non-compliance. Framework applicability/materiality decisions require an external, reviewed ruleset and are not implemented.
6. The result and twelve ordered stage records are persisted to SQLite. All stages currently run synchronously in one process. A stage is not a separate autonomous model or worker.

## Agent registry

| Stage | Current behavior |
|---|---|
| Orchestrator | Starts the synchronous workflow and persists its output. |
| Planner | Included in trace; describes available tasks, no dynamic planning engine yet. |
| Research | Reviews uploaded source evidence; no external research. |
| Web Search | Disabled; no external sources are searched. |
| Web Scraping | Disabled; user-provided URLs are not fetched. |
| Document Extraction | Parses supported text-bearing formats and candidate metrics. |
| ESG Mapping | Uses aliases and lexical similarity to map supplied questions. |
| RAG | Retrieval is limited to matching uploaded evidence; no embedding/vector index. |
| Calculation | No emission-factor-based calculation; only future safe same-unit aggregation is supported by core helper. |
| Compliance | Missing-answer status only; no framework/materiality rules. |
| Verification | Detects same metric/unit/year disagreements for review. |
| Report Generation | Returns sourced answer records and JSON report. |

## SQLite schema

- `documents(id, filename, mime_type, uploaded_at, text)`: original extracted text and document metadata (not original binary).
- `evidence(id, document_id, metric, value, unit, year, excerpt, source, confidence, reference)`: extracted candidate and provenance.
- `questions(id, question)`: active questionnaire.
- `runs(id, created_at, status, result)`: persisted serialized workflow result.
- `events(id, run_id, agent, status, detail, created_at)`: ordered agent trace events.

## API

See `README.md` for endpoint list and the live OpenAPI document at `/docs`. The dashboard uses the API directly and requires no separate frontend build.

## Azure topology

Azure DevOps executes tests and packages source as a ZIP; Bicep provisions a Linux App Service plan and Python 3.11 Web App; `AzureWebApp@1` deploys the ZIP. App Service home storage holds SQLite at `/home/data/esg.db` for a single-instance demonstration. There is no Docker image or container registry. The infrastructure does not provision managed database, object storage, identity, network isolation or monitoring resources.
