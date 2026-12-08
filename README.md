# ESG Sustainability Intelligence

An evidence-first ESG reporting starter platform: upload documents and a questionnaire, extract candidate metrics, map questions to source snippets, surface conflicting values, and export an auditable workflow result. Python/FastAPI serves a responsive browser dashboard. Azure deployment is provisioned with Bicep and delivered by Azure DevOps Pipelines—no Docker is used.

> **Scope and honesty:** This repository implements a runnable end-to-end MVP, not a fully validated enterprise compliance product. The 12 named agents are visible workflow stages with deterministic behavior, not independent LLM agents. There are no fabricated citations or model-generated answers. OCR for scanned PDFs, live web search/scraping, framework applicability rules, versioned emission factors, human approval controls, multi-user access control, and labelled accuracy benchmarks are not implemented. Unsupported claims are explicitly marked rather than guessed. Review every extracted value and answer before external reporting.

## Features

- Upload PDF (text layer), DOCX, XLSX/XLSM, CSV, TXT and Markdown up to 25 MiB.
- Extracts candidate label/value/unit/year snippets and keeps filename and line provenance (spreadsheet references currently use extracted row order).
- Add questions in the dashboard or import a CSV with questions in its first column.
- Twelve traceable workflow stages, evidence matching, missing-disclosure distinction, conflict review and JSON report export.
- SQLite-backed documents, evidence, questionnaire, runs and agent event history.
- Tests for extraction, mapping, conflicts and missing evidence.
- Azure Linux App Service deployment; Azure DevOps runs tests, provisions the Web App with Bicep, then deploys the Python package. No container or Dockerfile.

## Architecture

```text
Browser dashboard (static HTML/CSS/JS)
  └── FastAPI REST API
       ├── document parsers → candidate metric extraction → SQLite evidence + provenance
       ├── questionnaire → deterministic evidence mapping → conflict/missing checks
       └── workflow trace + JSON report + coverage metrics

Azure DevOps YAML → pytest/package → Bicep provisions Linux App Service → AzureWebApp deploy
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for APIs, data model, workflow limitations and operational notes.

## Run locally

Requires Python 3.11+.

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -q
uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>. The API schema is at <http://127.0.0.1:8000/docs>.

Optional configuration:

| Variable | Default | Description |
|---|---|---|
| `DATABASE_PATH` | `data/esg.db` | SQLite database location; choose persistent storage for deployed use. |

No LLM keys or external API credentials are required. No external web research is performed by default.

## Use the dashboard

1. Upload a machine-readable ESG report or a small data file containing lines such as `Electricity consumption: 125 MWh FY2024`.
2. Enter one question per line or import a CSV whose first column contains questions.
3. Save questions and run the workflow.
4. Review the answer, source snippet, filename, line and confidence. Treat all outputs as suggestions requiring human validation.
5. Review conflicts and export the JSON result for recordkeeping.

The extraction is intentionally conservative and currently handles recognizable text patterns; a document with zero extracted candidates can still be uploaded and reviewed as a source document.

## API quick reference

- `GET /health`, `GET /api/agents`
- `POST /api/documents` multipart `file`; `GET /api/documents`, `GET /api/evidence`
- `POST /api/questions` JSON `{"questions":["..."]}`; `POST /api/questions/csv` multipart `file`
- `POST /api/workflows/run`; `GET /api/workflows`; `GET /api/workflows/{id}/events`
- `GET /api/metrics`; `GET /api/report/latest`

## Azure and Azure DevOps deployment (without Docker)

### Prerequisites

- An Azure subscription and permission to create a resource group, App Service plan and Web App.
- An Azure DevOps project connected to this public GitHub repository (configure a GitHub service connection if required).
- An Azure Resource Manager service connection in Azure DevOps, named exactly as set in pipeline variable `azureServiceConnection`, authorized for the pipeline and permitted to create resources in the target subscription.

### Configure pipeline

1. In `azure-pipelines.yml`, replace `REPLACE_WITH_AZURE_SERVICE_CONNECTION` and `REPLACE_WITH_GLOBALLY_UNIQUE_APP_NAME`. App Service names must be globally unique, lowercase-compatible, and suitable for an `*.azurewebsites.net` hostname.
2. Set `resourceGroup` and `location` to your chosen Azure region/resource group naming.
3. In Azure DevOps, create a pipeline from `azure-pipelines.yml` and authorize its Azure service connection.
4. Push to `main` (or queue a run). The first stage installs dependencies and runs tests. On success, the deployment stage provisions App Service using `infra/main.bicep`, then deploys the Python app. Visit `https://<appName>.azurewebsites.net` and `/health`.

The Bicep template creates a Linux Basic B1 App Service Plan and HTTPS-only Linux Web App. The pipeline is configured for Python 3.11 and sets `DATABASE_PATH=/home/data/esg.db`. App Service persistent home storage is enabled. This SQLite setup is intended for a single-instance demo; do not scale out or use it for production-grade concurrent workloads. For production, migrate persistence to Azure Database for PostgreSQL or another managed database, use Blob Storage for originals, add authentication/authorization, private networking, secret management, backups, monitoring and retention policies. App Service pricing and regional availability vary; review Azure costs before provisioning.

The pipeline's startup command installs Python requirements when the app starts. For production, build dependencies during deployment/build and use a tested release process; startup-time installation can increase cold-start time. Azure resource provisioning and a live public deployment require credentials and subscription access from your own Azure DevOps project; this repository cannot provision resources on your behalf.

## Data, tests and accuracy

No benchmark dataset or labelled ground truth is included. `pytest -q` exercises unit-level behavior only; it is not an end-to-end accuracy evaluation. `/api/metrics` reports evidence coverage for the most recent run and intentionally returns `null` for extraction accuracy, auto-fill accuracy and validation pass rate. Coverage is not accuracy. To publish accuracy scores, assemble a licensed, representative ESG document/questionnaire corpus, label expected metrics/answers and source spans with reviewers, version the split, and report per-document and aggregate precision/recall/F1 with uncertainty and known limitations.

No demo video or live Azure URL is claimed in this repository. Record and upload a demonstration after configuring Azure resources; add the resulting video and deployment links to your submission materials.

## Security and privacy

This MVP has no authentication and accepts uploads; deploy it only in a controlled environment with non-sensitive sample data. Uploaded document text is stored in SQLite. Avoid confidential data until access control, encryption, retention and deletion workflows are implemented. Configure Azure access restrictions or authentication before sharing a public deployment. Do not treat generated outputs as legal, assurance or compliance advice.

## License

No license has been selected. Add a license before reusing or distributing this software.
