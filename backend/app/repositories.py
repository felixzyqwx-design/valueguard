from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.database import Database
from app.models import AuditRow, ReviewEvent


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_datetime(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


@dataclass(frozen=True)
class NewTask:
    audit_id: str
    source_name: str
    source_type: str
    detector_mode: str
    is_demo: bool
    status: str
    total_rows: int
    model_name: str = ""
    prompt_version: str = ""
    created_at: datetime = field(default_factory=_utcnow)


@dataclass(frozen=True)
class TaskRecord(NewTask):
    processed_rows: int = 0
    error_rows: int = 0
    review_count: int = 0
    metrics: dict[str, Any] = field(default_factory=dict)
    error_summary: str = ""
    started_at: datetime | None = None
    completed_at: datetime | None = None


@dataclass(frozen=True)
class SourceRow:
    source_row_id: str
    position: int
    text: str


@dataclass(frozen=True)
class StoredSourceRow(SourceRow):
    record_id: str
    audit_id: str
    status: str = "pending"


@dataclass(frozen=True)
class StoredAuditRow:
    audit_id: str
    source_name: str
    task_created_at: datetime
    row: AuditRow


class AuditRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def create_task(self, task: NewTask) -> None:
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO audit_tasks(
                    audit_id, source_name, source_type, detector_mode, is_demo,
                    status, total_rows, model_name, prompt_version, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task.audit_id,
                    task.source_name,
                    task.source_type,
                    task.detector_mode,
                    int(task.is_demo),
                    task.status,
                    task.total_rows,
                    task.model_name,
                    task.prompt_version,
                    task.created_at.isoformat(),
                ),
            )

    def add_source_rows(self, audit_id: str, rows: list[SourceRow]) -> list[StoredSourceRow]:
        stored = [
            StoredSourceRow(
                record_id=str(uuid.uuid4()),
                audit_id=audit_id,
                source_row_id=str(row.source_row_id),
                position=row.position,
                text=row.text,
            )
            for row in rows
        ]
        with self.database.connect() as connection:
            connection.executemany(
                """
                INSERT INTO audit_rows(
                    record_id, audit_id, source_row_id, position, text, status
                ) VALUES (?, ?, ?, ?, ?, 'pending')
                """,
                [
                    (row.record_id, row.audit_id, row.source_row_id, row.position, row.text)
                    for row in stored
                ],
            )
        return stored

    def get_task(self, audit_id: str) -> TaskRecord | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM audit_tasks WHERE audit_id = ?",
                (audit_id,),
            ).fetchone()
        return self._task_from_row(row) if row else None

    def list_tasks(self, limit: int = 20) -> list[TaskRecord]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM audit_tasks ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._task_from_row(row) for row in rows]

    def update_task(self, audit_id: str, **changes: Any) -> None:
        allowed = {
            "status",
            "processed_rows",
            "error_rows",
            "review_count",
            "metrics_json",
            "error_summary",
            "started_at",
            "completed_at",
        }
        invalid = set(changes) - allowed
        if invalid:
            raise ValueError(f"Unsupported task fields: {sorted(invalid)}")
        if not changes:
            return
        values: list[Any] = []
        assignments: list[str] = []
        for name, value in changes.items():
            assignments.append(f"{name} = ?")
            if name == "metrics_json" and not isinstance(value, str):
                value = json.dumps(value, ensure_ascii=False)
            if isinstance(value, datetime):
                value = value.isoformat()
            values.append(value)
        values.append(audit_id)
        with self.database.connect() as connection:
            cursor = connection.execute(
                f"UPDATE audit_tasks SET {', '.join(assignments)} WHERE audit_id = ?",
                values,
            )
            if cursor.rowcount != 1:
                raise KeyError(f"Audit task not found: {audit_id}")

    def mark_stale_running_interrupted(self) -> int:
        with self.database.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE audit_tasks
                SET status = 'interrupted',
                    error_summary = 'service restarted before task completion',
                    completed_at = ?
                WHERE status = 'running'
                """,
                (_utcnow().isoformat(),),
            )
        return int(cursor.rowcount)

    def list_pending_rows(self, audit_id: str) -> list[StoredSourceRow]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT record_id, audit_id, source_row_id, position, text, status
                FROM audit_rows
                WHERE audit_id = ? AND status = 'pending'
                ORDER BY position
                """,
                (audit_id,),
            ).fetchall()
        return [
            StoredSourceRow(
                record_id=str(row["record_id"]),
                audit_id=str(row["audit_id"]),
                source_row_id=str(row["source_row_id"]),
                position=int(row["position"]),
                text=str(row["text"]),
                status=str(row["status"]),
            )
            for row in rows
        ]

    def save_row_result(self, audit_id: str, result: AuditRow) -> None:
        with self.database.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE audit_rows SET
                    status = ?, binary_label = ?, binary_confidence = ?,
                    confidence_source = ?, category = ?, reason = ?, evidence = ?,
                    used_llm = ?, parsed_ok = ?, review_required = ?, review_status = ?,
                    model_name = ?, prompt_version = ?, input_tokens = ?, output_tokens = ?,
                    retry_count = ?, raw_response = ?, final_binary_label = ?,
                    final_category = ?, final_reason = ?, elapsed_sec = ?, error = ?
                WHERE audit_id = ? AND record_id = ?
                """,
                (
                    result.status,
                    result.binary_label,
                    result.binary_confidence,
                    result.confidence_source,
                    result.category,
                    result.reason,
                    result.evidence,
                    int(result.used_llm),
                    None if result.parsed_ok is None else int(result.parsed_ok),
                    int(result.review_required),
                    result.review_status,
                    result.model_name,
                    result.prompt_version,
                    result.input_tokens,
                    result.output_tokens,
                    result.retry_count,
                    result.raw_response,
                    result.final_binary_label,
                    result.final_category,
                    result.final_reason,
                    result.elapsed_sec,
                    result.error,
                    audit_id,
                    result.record_id,
                ),
            )
            if cursor.rowcount != 1:
                raise KeyError(f"Audit row not found: {result.record_id}")

    def list_rows(self, audit_id: str) -> list[AuditRow]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM audit_rows WHERE audit_id = ? ORDER BY position",
                (audit_id,),
            ).fetchall()
        return [self._audit_row_from_row(row) for row in rows]

    def get_row(self, record_id: str) -> StoredAuditRow | None:
        with self.database.connect() as connection:
            row = connection.execute(
                """
                SELECT r.*, t.source_name, t.created_at AS task_created_at
                FROM audit_rows r
                JOIN audit_tasks t ON t.audit_id = r.audit_id
                WHERE r.record_id = ?
                """,
                (record_id,),
            ).fetchone()
        if row is None:
            return None
        return StoredAuditRow(
            audit_id=str(row["audit_id"]),
            source_name=str(row["source_name"]),
            task_created_at=datetime.fromisoformat(row["task_created_at"]),
            row=self._audit_row_from_row(row),
        )

    def list_review_rows(self, status: str = "pending", limit: int = 100) -> list[StoredAuditRow]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT r.*, t.source_name, t.created_at AS task_created_at
                FROM audit_rows r
                JOIN audit_tasks t ON t.audit_id = r.audit_id
                WHERE r.review_status = ?
                ORDER BY t.created_at DESC, r.position
                LIMIT ?
                """,
                (status, limit),
            ).fetchall()
        return [
            StoredAuditRow(
                audit_id=str(row["audit_id"]),
                source_name=str(row["source_name"]),
                task_created_at=datetime.fromisoformat(row["task_created_at"]),
                row=self._audit_row_from_row(row),
            )
            for row in rows
        ]

    def save_review(self, event: ReviewEvent, reviewed_row: AuditRow) -> None:
        with self.database.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE audit_rows
                SET review_required = 0, review_status = ?, final_binary_label = ?,
                    final_category = ?, final_reason = ?
                WHERE record_id = ?
                """,
                (
                    reviewed_row.review_status,
                    reviewed_row.final_binary_label,
                    reviewed_row.final_category,
                    reviewed_row.final_reason,
                    reviewed_row.record_id,
                ),
            )
            if cursor.rowcount != 1:
                raise KeyError(f"Audit row not found: {reviewed_row.record_id}")
            connection.execute(
                """
                INSERT INTO review_events(
                    event_id, row_id, audit_id, action, operator, note,
                    before_json, after_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.row_id,
                    event.audit_id,
                    event.action,
                    event.operator,
                    event.note,
                    json.dumps(event.before, ensure_ascii=False),
                    json.dumps(event.after, ensure_ascii=False),
                    event.created_at.isoformat(),
                ),
            )

    def list_review_events(self, record_id: str) -> list[ReviewEvent]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM review_events WHERE row_id = ? ORDER BY created_at",
                (record_id,),
            ).fetchall()
        return [
            ReviewEvent(
                event_id=str(row["event_id"]),
                row_id=str(row["row_id"]),
                audit_id=str(row["audit_id"]),
                action=str(row["action"]),
                operator=str(row["operator"]),
                note=str(row["note"]),
                before=json.loads(row["before_json"]),
                after=json.loads(row["after_json"]),
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    def list_task_review_events(self, audit_id: str) -> list[ReviewEvent]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM review_events WHERE audit_id = ? ORDER BY created_at",
                (audit_id,),
            ).fetchall()
        return [
            ReviewEvent(
                event_id=str(row["event_id"]),
                row_id=str(row["row_id"]),
                audit_id=str(row["audit_id"]),
                action=str(row["action"]),
                operator=str(row["operator"]),
                note=str(row["note"]),
                before=json.loads(row["before_json"]),
                after=json.loads(row["after_json"]),
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    @staticmethod
    def _task_from_row(row: Any) -> TaskRecord:
        return TaskRecord(
            audit_id=str(row["audit_id"]),
            source_name=str(row["source_name"]),
            source_type=str(row["source_type"]),
            detector_mode=str(row["detector_mode"]),
            is_demo=bool(row["is_demo"]),
            status=str(row["status"]),
            total_rows=int(row["total_rows"]),
            model_name=str(row["model_name"]),
            prompt_version=str(row["prompt_version"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            processed_rows=int(row["processed_rows"]),
            error_rows=int(row["error_rows"]),
            review_count=int(row["review_count"]),
            metrics=json.loads(row["metrics_json"] or "{}"),
            error_summary=str(row["error_summary"]),
            started_at=_parse_datetime(row["started_at"]),
            completed_at=_parse_datetime(row["completed_at"]),
        )

    @staticmethod
    def _audit_row_from_row(row: Any) -> AuditRow:
        return AuditRow(
            record_id=str(row["record_id"]),
            row_id=str(row["source_row_id"]),
            text=str(row["text"]),
            status=str(row["status"]),
            binary_label=str(row["binary_label"]),
            binary_confidence=row["binary_confidence"],
            confidence_source=str(row["confidence_source"]),
            category=str(row["category"]),
            reason=str(row["reason"]),
            evidence=str(row["evidence"]),
            used_llm=bool(row["used_llm"]),
            parsed_ok=None if row["parsed_ok"] is None else bool(row["parsed_ok"]),
            review_required=bool(row["review_required"]),
            review_status=str(row["review_status"]),
            model_name=str(row["model_name"]),
            prompt_version=str(row["prompt_version"]),
            input_tokens=int(row["input_tokens"]),
            output_tokens=int(row["output_tokens"]),
            retry_count=int(row["retry_count"]),
            raw_response=str(row["raw_response"]),
            final_binary_label=str(row["final_binary_label"]),
            final_category=str(row["final_category"]),
            final_reason=str(row["final_reason"]),
            elapsed_sec=float(row["elapsed_sec"]),
            error=str(row["error"]),
        )
