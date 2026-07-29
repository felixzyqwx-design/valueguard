<div align="center">

# ValueGuard

### Human-in-the-loop Chinese text risk auditing

Turn unstructured Chinese text into traceable review tasks, structured risk
decisions, human overrides, and downloadable audit artifacts.

[![CI](https://github.com/felixzyqwx-design/valueguard/actions/workflows/ci.yml/badge.svg)](https://github.com/felixzyqwx-design/valueguard/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-2f855a.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg?logo=python&logoColor=white)](backend/requirements.txt)
[![React](https://img.shields.io/badge/React-19-149ECA.svg?logo=react&logoColor=white)](frontend/package.json)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688.svg?logo=fastapi&logoColor=white)](backend/requirements.txt)

</div>

![ValueGuard dashboard](docs/assets/dashboard.png)

## Overview

ValueGuard is a production-minded reference implementation for Chinese text
risk auditing. It combines asynchronous batch processing, pluggable detectors,
human review, SQLite persistence, and reproducible report generation in one
small deployable system.

The project is intentionally more than a model demo. A model prediction is only
the beginning of the workflow: uncertain records enter a review queue, model
and human conclusions are stored separately, every task remains inspectable,
and results can be exported for downstream analysis.

> ValueGuard is a decision-support tool, not an automated enforcement system.
> High-impact decisions should always follow an organization-specific policy
> and qualified human review.

## Highlights

- **Single and batch auditing** for text, UTF-8 CSV, and TXT inputs.
- **Asynchronous jobs** with progress polling, row-level error isolation, and
  interrupted-task recovery.
- **Pluggable detection** through deterministic demo rules, a DeepSeek-compatible
  OpenAI API, or an optional local BERT + LLM pipeline.
- **Human-in-the-loop review** with confirm/override actions and immutable model
  conclusions.
- **Audit history** backed by SQLite, including reviewed and pending records.
- **Structured artifacts** in CSV, JSON, and Markdown.
- **Operational safeguards** such as request IDs, redacted logs, bounded retries,
  token accounting, and credential-free release bundles.
- **Quality gates** covering pytest, TypeScript, production builds, dependency
  audit, and desktop/mobile Playwright workflows.

## Architecture

```mermaid
flowchart LR
    UI[React audit console] -->|REST / multipart| API[FastAPI]
    API --> JOB[Background job runner]
    JOB --> DET{Detector adapter}
    DET --> DEMO[Deterministic demo]
    DET --> LLM[DeepSeek-compatible LLM]
    DET --> LOCAL[Local BERT + on-demand LLM]
    JOB --> DB[(SQLite)]
    DB --> REVIEW[Human review queue]
    REVIEW --> DB
    DB --> REPORT[CSV / JSON / Markdown]
```

The backend keeps detector logic behind a small interface. Product behavior
such as uploads, persistence, review, and reporting therefore stays independent
from the selected model provider.

## Detector Modes

| Mode | Behavior | Intended use |
| --- | --- | --- |
| `demo` | Deterministic rules, no network or model claims | UI, CI, workflow validation |
| `llm` | One structured LLM decision per valid row | Real API-backed auditing |
| `task1` | Local binary classifier; LLM only for violations | Lower LLM usage with local weights |
| `auto` | `task1` -> `llm` -> `demo` fallback | Portable deployments |

The active mode and model boundary are exposed by `/api/v1/system/info` and in
the application header. Demo output is never presented as measured model
accuracy.

## Quick Start

### Docker Compose

```bash
git clone https://github.com/felixzyqwx-design/valueguard.git
cd valueguard
docker compose up --build
```

Open:

- Web console: <http://127.0.0.1:5173>
- OpenAPI docs: <http://127.0.0.1:8000/docs>

Docker Compose starts in `demo` mode by default, so the complete workflow is
available without credentials.

### Local Development

Backend:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
.\scripts\start_backend.ps1 -Mode demo
```

Frontend, in another terminal:

```powershell
cd frontend
npm ci
cd ..
.\scripts\start_frontend.ps1
```

### API-backed Detection

Keep credentials in the current shell or a local `.env`; never commit them:

```powershell
$env:LLM_API_KEY = "<your-api-key>"
$env:LLM_BASE_URL = "https://api.deepseek.com"
$env:LLM_MODEL = "<available-model-name>"
.\scripts\start_backend.ps1 -Mode llm
```

See [.env.example](.env.example) for all supported settings.

## Core Workflow

1. Submit one text record or upload a CSV/TXT file.
2. Poll an asynchronous audit task until it reaches a terminal state.
3. Inspect binary decisions, categories, evidence, usage, and row errors.
4. Route ambiguous or explicitly flagged results to human review.
5. Confirm or override without deleting the original model conclusion.
6. Reopen historical tasks and download reproducible artifacts.

## API Surface

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Liveness and readiness |
| `GET` | `/api/v1/system/info` | Active detector and runtime capabilities |
| `POST` | `/api/v1/audits/text` | Submit one text record |
| `POST` | `/api/v1/audits/files` | Submit CSV or TXT input |
| `GET` | `/api/v1/audits/{id}/progress` | Poll task progress |
| `GET` | `/api/v1/audits/{id}` | Retrieve full audit detail |
| `GET` | `/api/v1/reviews` | List pending or completed reviews |
| `POST` | `/api/v1/rows/{id}/reviews` | Confirm or override a row |

The generated OpenAPI document is the canonical request/response reference.
See [docs/api.md](docs/api.md) for examples and semantics.

## Quality

```powershell
# Backend
.\.venv\Scripts\python.exe -m pytest backend\tests -q

# Frontend
cd frontend
npm run typecheck
npm run build
npm audit --audit-level=high
npm run test:e2e
```

The release verifier runs the same gates against isolated demo services:

```powershell
.\scripts\verify_release.ps1 -BackendPort 18000 -FrontendPort 15170
```

## Repository Layout

```text
backend/       FastAPI, jobs, detectors, persistence, review, reporting
frontend/      React + TypeScript console and Playwright workflows
integrations/  Optional local classifier adapter
samples/       Reproducible mixed and edge-case inputs
scripts/       Local startup, verification, and release tooling
docs/          Architecture, API, deployment, and security notes
```

## Security and Privacy

- No API key, `.env`, database, model weight, or audit output is committed.
- Raw provider responses can be disabled with
  `VALUEGUARD_KEEP_RAW_RESPONSE=false`.
- Logs are structured and credential-shaped values are redacted.
- Uploaded content remains local except when an API-backed detector is enabled.
- The default deployment is designed for local or trusted-network evaluation;
  authentication and tenant isolation are roadmap items.

Read [SECURITY.md](SECURITY.md) before exposing the service outside a trusted
environment.

## Roadmap

- [ ] Authentication, authorization, and reviewer roles
- [ ] PostgreSQL and durable distributed job queues
- [ ] Policy packs and organization-specific taxonomies
- [ ] Dataset-backed evaluation and threshold calibration
- [ ] Prometheus metrics, tracing, and alerting
- [ ] Object storage and signed artifact downloads

## Contributing

Issues and focused pull requests are welcome. Please read
[CONTRIBUTING.md](CONTRIBUTING.md) before proposing a change.

## License

Released under the [MIT License](LICENSE).
