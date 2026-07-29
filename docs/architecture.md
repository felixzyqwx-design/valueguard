# Architecture

## Design goals

ValueGuard separates model inference from audit workflow concerns:

- detector providers can change without rewriting uploads, jobs, persistence,
  review, or reporting;
- a model conclusion remains immutable after human review;
- one failed row does not terminate a batch;
- runtime capabilities and detector mode remain observable.

## Components

### React console

The frontend submits text or files, polls background jobs, renders structured
results, manages review actions, and reopens historical tasks. It contains no
provider credential.

### FastAPI application

Routers expose health, audit, artifact, and review resources. The application
container wires settings, storage, repositories, detector, job runner, and
review service explicitly.

### Background job runner

Accepted requests are persisted before processing. Workers claim pending rows,
invoke the detector with bounded concurrency, isolate row-level errors, update
task progress, and build artifacts at terminal state.

### Detector adapters

All detection modes return one normalized `DetectionResult`.

- `demo`: deterministic workflow fixture.
- `llm`: OpenAI-compatible chat completion with JSON parsing and semantic
  validation.
- `task1`: local binary classifier followed by LLM categorization only when the
  binary result is violating.
- `auto`: capability-based fallback.

### Persistence and review

SQLite stores task state, source rows, model fields, final fields, and append-only
review events. A review updates only final decision fields; the original model
fields remain available for audit and debugging.

## Failure model

- malformed or duplicate inputs are skipped with an explicit reason;
- provider timeouts use bounded retries;
- parsing failures become row errors or review candidates;
- stale running tasks are marked interrupted after restart;
- artifact generation is repeatable from persisted task state.

## Production extension points

For larger deployments, replace SQLite and the in-process runner with
PostgreSQL and a durable queue while retaining API and detector contracts.
Authentication, reviewer roles, object storage, and observability exporters
should be added before multi-user deployment.
