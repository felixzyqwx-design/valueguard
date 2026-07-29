# API Guide

Interactive OpenAPI documentation is available at `/docs` while the backend is
running.

## Submit one text record

```bash
curl -X POST http://127.0.0.1:8000/api/v1/audits/text \
  -H "Content-Type: application/json" \
  -d '{"text":"待审计的中文文本"}'
```

The response is an accepted task, not the final result:

```json
{
  "audit_id": "uuid",
  "status": "queued",
  "source_name": "single-text",
  "total_rows": 1,
  "processed_rows": 0
}
```

## Poll progress

```bash
curl http://127.0.0.1:8000/api/v1/audits/{audit_id}/progress
```

Terminal statuses are `completed`, `partial_failed`, `failed`, and
`interrupted`.

## Upload a file

```bash
curl -X POST http://127.0.0.1:8000/api/v1/audits/files \
  -F "file=@samples/case1_mixed.csv"
```

CSV input must contain a `text` column. TXT input is processed line by line.

## Retrieve task detail

```bash
curl http://127.0.0.1:8000/api/v1/audits/{audit_id}
```

Each row distinguishes:

- model fields: `binary_label`, `category`, `reason`;
- review state: `review_required`, `review_status`;
- final fields: `final_binary_label`, `final_category`, `final_reason`.

## Review a row

Confirm the model conclusion:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/rows/{record_id}/reviews \
  -H "Content-Type: application/json" \
  -d '{
    "action":"confirm",
    "operator":"reviewer",
    "note":"Verified against the internal policy"
  }'
```

Override the final conclusion:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/rows/{record_id}/reviews \
  -H "Content-Type: application/json" \
  -d '{
    "action":"override",
    "operator":"reviewer",
    "note":"Context changes the final assessment",
    "final_binary_label":"违反",
    "final_category":"网络安全",
    "final_reason":"Manual review conclusion"
  }'
```

Review events are append-only. Overriding a row does not replace its original
model output.
