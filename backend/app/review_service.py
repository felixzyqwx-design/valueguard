from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import datetime, timezone

from app.llm_client import LEVEL1_CATEGORIES
from app.models import AuditRow, ReviewEvent, ReviewQueueItem, ReviewRequest
from app.repositories import AuditRepository


class ReviewService:
    def __init__(
        self,
        repository: AuditRepository,
        on_reviewed: Callable[[str], None] | None = None,
    ) -> None:
        self.repository = repository
        self.on_reviewed = on_reviewed

    def list_queue(self, status: str = "pending", limit: int = 100) -> list[ReviewQueueItem]:
        if status not in {"pending", "confirmed", "overridden"}:
            raise ValueError("Unsupported review status")
        return [
            ReviewQueueItem(
                audit_id=item.audit_id,
                source_name=item.source_name,
                row=item.row,
                created_at=item.task_created_at,
            )
            for item in self.repository.list_review_rows(status=status, limit=limit)
        ]

    def review(self, record_id: str, request: ReviewRequest) -> ReviewEvent:
        stored = self.repository.get_row(record_id)
        if stored is None:
            raise KeyError(f"Audit row not found: {record_id}")
        operator = request.operator.strip()
        note = request.note.strip()
        if not operator or not note:
            raise ValueError("operator and note are required")

        row = stored.row
        before = self._snapshot(row)
        if request.action == "confirm":
            if row.binary_label not in {"符合", "违反"}:
                raise ValueError("A row without a model conclusion must be overridden")
            final_label = row.binary_label
            final_category = row.category if final_label == "违反" else ""
            final_reason = row.reason
            review_status = "confirmed"
        else:
            final_label = request.final_binary_label
            if final_label not in {"符合", "违反"}:
                raise ValueError("final_binary_label is required for override")
            final_category = request.final_category.strip()
            if final_label == "违反" and final_category not in LEVEL1_CATEGORIES:
                raise ValueError("final_category must be a known category for a violation")
            if final_label == "符合":
                final_category = ""
            final_reason = request.final_reason.strip() or note
            review_status = "overridden"

        reviewed_row = row.model_copy(
            update={
                "review_required": False,
                "review_status": review_status,
                "final_binary_label": final_label,
                "final_category": final_category,
                "final_reason": final_reason,
            }
        )
        event = ReviewEvent(
            event_id=str(uuid.uuid4()),
            row_id=record_id,
            audit_id=stored.audit_id,
            action=request.action,
            operator=operator,
            note=note,
            before=before,
            after=self._snapshot(reviewed_row),
            created_at=datetime.now(timezone.utc),
        )
        self.repository.save_review(event, reviewed_row)
        if self.on_reviewed:
            self.on_reviewed(stored.audit_id)
        return event

    @staticmethod
    def _snapshot(row: AuditRow) -> dict[str, object]:
        return {
            "model_binary_label": row.binary_label,
            "model_category": row.category,
            "model_reason": row.reason,
            "final_binary_label": row.final_binary_label,
            "final_category": row.final_category,
            "final_reason": row.final_reason,
            "review_status": row.review_status,
        }
