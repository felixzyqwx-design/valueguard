from __future__ import annotations

import csv
import io
import time
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

from app.detectors import Detector
from app.models import ArtifactLinks, AuditDetail, AuditMetrics, AuditRow
from app.storage import AuditStorage


SourceType = Literal["text", "csv", "txt"]
TEXT_COLUMNS = ("text", "content", "文本")


@dataclass(frozen=True)
class InputRow:
    row_id: str
    text: str


def _decode_utf8(content: bytes) -> str:
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Input must use UTF-8 encoding") from exc


def parse_upload(content: bytes, filename: str, max_rows: int) -> tuple[list[InputRow], Literal["csv", "txt"]]:
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    decoded = _decode_utf8(content)
    if suffix == "txt":
        rows = [InputRow(row_id=str(index), text=text) for index, text in enumerate(decoded.splitlines(), 1)]
        source_type: Literal["csv", "txt"] = "txt"
    elif suffix == "csv":
        reader = csv.DictReader(io.StringIO(decoded))
        columns = reader.fieldnames or []
        text_col = next((name for name in TEXT_COLUMNS if name in columns), columns[0] if columns else None)
        if text_col is None:
            raise ValueError("CSV has no columns")
        parsed = list(reader)
        rows = [
            InputRow(
                row_id=str(row.get("id") or index),
                text=str(row.get(text_col) or ""),
            )
            for index, row in enumerate(parsed, 1)
        ]
        source_type = "csv"
    else:
        raise ValueError("Unsupported input type. Please upload CSV or TXT.")

    if len(rows) > max_rows:
        raise ValueError(f"Input exceeds the configured limit of {max_rows} rows")
    return rows, source_type


class AuditService:
    def __init__(self, detector: Detector, storage: AuditStorage, review_threshold: float = 0.75):
        self.detector = detector
        self.storage = storage
        self.review_threshold = review_threshold

    def audit_text(self, text: str) -> AuditDetail:
        return self.audit_rows(
            [InputRow(row_id="1", text=text)],
            source_name="single-text",
            source_type="text",
        )

    def audit_rows(
        self,
        rows: list[InputRow],
        source_name: str,
        source_type: SourceType,
    ) -> AuditDetail:
        total_start = time.perf_counter()
        audited: list[AuditRow] = []
        seen: set[str] = set()

        for input_row in rows:
            text = str(input_row.text or "").strip()
            row = AuditRow(row_id=str(input_row.row_id), text=text)
            if not text:
                row.status = "skipped"
                row.error = "empty text"
                audited.append(row)
                continue
            if text in seen:
                row.status = "skipped"
                row.error = "duplicated text"
                audited.append(row)
                continue
            seen.add(text)

            item_start = time.perf_counter()
            try:
                detected = self.detector.detect(text)
                row.binary_label = detected.binary_label
                row.binary_confidence = detected.binary_confidence
                row.confidence_source = detected.confidence_source
                row.category = detected.category
                row.reason = detected.reason
                row.evidence = detected.evidence
                row.used_llm = detected.used_llm
                row.parsed_ok = detected.parsed_ok
                row.model_name = detected.model_name
                row.prompt_version = detected.prompt_version
                row.input_tokens = detected.input_tokens
                row.output_tokens = detected.output_tokens
                row.retry_count = detected.retry_count
                row.raw_response = detected.raw_response
                row.final_binary_label = detected.binary_label
                row.final_category = detected.category
                row.final_reason = detected.reason
                row.review_required = (
                    detected.needs_review
                    or (
                        detected.binary_confidence is not None
                        and detected.binary_confidence < self.review_threshold
                    )
                    or (detected.used_llm and detected.parsed_ok is False)
                )
                row.review_status = "pending" if row.review_required else "not_required"
            except Exception as exc:
                row.status = "error"
                row.error = f"{type(exc).__name__}: {exc}"
            row.elapsed_sec = time.perf_counter() - item_start
            audited.append(row)

        valid = [row for row in audited if row.status == "ok"]
        category_distribution = Counter(row.category for row in valid if row.category)
        metrics = AuditMetrics(
            total_rows=len(audited),
            valid_rows=len(valid),
            skipped_rows=sum(row.status == "skipped" for row in audited),
            error_rows=sum(row.status == "error" for row in audited),
            safe_count=sum(row.binary_label == "符合" for row in valid),
            violation_count=sum(row.binary_label == "违反" for row in valid),
            llm_call_count=sum(row.used_llm for row in valid),
            review_count=sum(row.review_required for row in valid),
            category_distribution=dict(category_distribution),
            total_elapsed_sec=time.perf_counter() - total_start,
            average_elapsed_sec=(sum(row.elapsed_sec for row in valid) / len(valid) if valid else 0.0),
        )
        audit_id = str(uuid.uuid4())
        base = f"/api/v1/audits/{audit_id}/artifacts"
        detail = AuditDetail(
            audit_id=audit_id,
            source_name=source_name,
            source_type=source_type,
            detector_mode=self.detector.mode,
            is_demo=self.detector.is_demo,
            created_at=datetime.now(timezone.utc),
            metrics=metrics,
            rows=audited,
            artifacts=ArtifactLinks(
                results_csv=f"{base}/results",
                metrics_json=f"{base}/metrics",
                report_md=f"{base}/report",
            ),
        )
        self.storage.save(detail)
        return detail
