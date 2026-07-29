# Deployment

## Local evaluation

The fastest credential-free path is:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt

cd frontend
npm ci
cd ..

.\scripts\start_backend.ps1 -Mode demo
.\scripts\start_frontend.ps1
```

## Docker Compose

```bash
docker compose up --build
```

Runtime directories are mounted from the host:

- `state/` for SQLite;
- `outputs/` for generated artifacts;
- optional `models/` and `data/` for the local classifier.

## API-backed mode

Set environment variables before starting the backend:

```text
VALUEGUARD_DETECTOR_MODE=llm
LLM_API_KEY=...
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=<available-model-name>
```

For sensitive workloads, also consider:

```text
VALUEGUARD_KEEP_RAW_RESPONSE=false
VALUEGUARD_LLM_CONCURRENCY=2
VALUEGUARD_LLM_TIMEOUT_SEC=60
VALUEGUARD_LLM_MAX_RETRIES=2
```

## Production checklist

The default stack is not internet-hardened. Before production use:

1. place the application behind TLS and an authenticated reverse proxy;
2. introduce user identities, reviewer roles, and authorization checks;
3. migrate SQLite to PostgreSQL and use a durable queue;
4. move artifacts to controlled object storage;
5. configure retention, deletion, backup, and disaster recovery;
6. export metrics and traces to a monitored platform;
7. calibrate the detector against an independently labeled dataset;
8. complete privacy, provider, and policy review.
