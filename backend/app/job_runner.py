from __future__ import annotations

import queue
import threading
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from app.audit_service import InputRow, SourceType
from app.config import Settings
from app.detectors import Detector
from app.models import (
    ArtifactLinks,
    AuditAccepted,
    AuditDetail,
    AuditMetrics,
    AuditProgress,
    AuditRow,
    AuditSummary,
)
from app.repositories import AuditRepository, NewTask, SourceRow, StoredSourceRow, TaskRecord
from app.storage import AuditStorage


TERMINAL_STATUSES = {"completed", "partial_failed", "failed", "interrupted"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class JobRunner:
    def __init__(
        self,
        *,
        settings: Settings,
        detector: Detector,
        repository: AuditRepository,
        storage: AuditStorage,
    ) -> None:
        self.settings = settings
        self.detector = detector
        self.repository = repository
        self.storage = storage
        self._queue: queue.Queue[str] = queue.Queue()
        self._queued_ids: set[str] = set()
        self._queue_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def _metadata(self) -> tuple[str, str]:
        if self.detector.mode == "llm":
            return self.settings.llm_model, self.settings.prompt_version
        if self.detector.mode == "task1":
            return "task1-bert-rbt3", self.settings.prompt_version
        return "demo-rules-v1", ""

    def submit(
        self,
        rows: list[InputRow],
        *,
        source_name: str,
        source_type: SourceType,
    ) -> AuditAccepted:
        audit_id = str(uuid.uuid4())
        model_name, prompt_version = self._metadata()
        task = NewTask(
            audit_id=audit_id,
            source_name=source_name,
            source_type=source_type,
            detector_mode=self.detector.mode,
            is_demo=self.detector.is_demo,
            status="queued",
            total_rows=len(rows),
            model_name=model_name,
            prompt_version=prompt_version,
        )
        self.repository.create_task(task)
        self.repository.add_source_rows(
            audit_id,
            [
                SourceRow(source_row_id=row.row_id, position=index, text=str(row.text or ""))
                for index, row in enumerate(rows, 1)
            ],
        )
        self._enqueue(audit_id)
        return AuditAccepted(
            audit_id=audit_id,
            status="queued",
            source_name=source_name,
            total_rows=len(rows),
        )

    def _enqueue(self, audit_id: str) -> None:
        with self._queue_lock:
            if audit_id in self._queued_ids:
                return
            self._queued_ids.add(audit_id)
            self._queue.put(audit_id)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self.repository.mark_stale_running_interrupted()
        for task in self.repository.list_tasks(limit=10_000):
            if task.status == "queued":
                self._enqueue(task.audit_id)
        self._stop.clear()
        self._thread = threading.Thread(target=self._worker, name="valueguard-job-runner", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=max(self.settings.llm_timeout_sec + 1, 2))
        close = getattr(self.detector, "client", None)
        if close is not None and hasattr(close, "close"):
            close.close()

    def _worker(self) -> None:
        while not self._stop.is_set():
            self.run_once(block=True)

    def run_once(self, *, block: bool = False) -> bool:
        try:
            audit_id = self._queue.get(
                block=block,
                timeout=self.settings.job_poll_interval_sec if block else None,
            )
        except queue.Empty:
            return False
        with self._queue_lock:
            self._queued_ids.discard(audit_id)
        try:
            self._execute(audit_id)
        finally:
            self._queue.task_done()
        return True

    def _execute(self, audit_id: str) -> None:
        task = self.repository.get_task(audit_id)
        if task is None or task.status != "queued":
            return
        started_perf = time.perf_counter()
        started_at = _utcnow()
        self.repository.update_task(audit_id, status="running", started_at=started_at)
        pending = self.repository.list_pending_rows(audit_id)
        seen: set[str] = set()
        valid_inputs: list[StoredSourceRow] = []

        for source in pending:
            text = source.text.strip()
            if not text:
                self._save_skipped(source, "empty text")
                self._update_progress(audit_id)
                continue
            if text in seen:
                self._save_skipped(source, "duplicated text")
                self._update_progress(audit_id)
                continue
            seen.add(text)
            valid_inputs.append(source)

        workers = self.settings.llm_concurrency if self.detector.mode == "llm" else 1
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="valueguard-detect") as pool:
            futures = {pool.submit(self._detect_row, source): source for source in valid_inputs}
            for future in as_completed(futures):
                result = future.result()
                self.repository.save_row_result(audit_id, result)
                self._update_progress(audit_id)

        rows = self.repository.list_rows(audit_id)
        metrics = self._metrics(rows, time.perf_counter() - started_perf)
        errors = metrics.error_rows
        successful_or_skipped = metrics.valid_rows + metrics.skipped_rows
        status = "completed" if errors == 0 else ("partial_failed" if successful_or_skipped else "failed")
        completed_at = _utcnow()
        error_summary = f"{errors} row(s) failed" if errors else ""
        self.repository.update_task(
            audit_id,
            processed_rows=len(rows),
            error_rows=errors,
            review_count=metrics.review_count,
            metrics_json=metrics.model_dump(mode="json"),
        )
        detail = self.get_detail(audit_id)
        if detail is None:
            raise RuntimeError(f"Audit task disappeared during execution: {audit_id}")
        detail = detail.model_copy(
            update={
                "status": status,
                "completed_at": completed_at,
                "error_summary": error_summary,
            }
        )
        try:
            self.storage.save(detail)
        except Exception as exc:
            self.repository.update_task(
                audit_id,
                status="failed",
                completed_at=completed_at,
                error_summary=f"artifact generation failed: {type(exc).__name__}",
            )
            return
        self.repository.update_task(
            audit_id,
            status=status,
            completed_at=completed_at,
            error_summary=error_summary,
        )

    def _save_skipped(self, source: StoredSourceRow, reason: str) -> None:
        self.repository.save_row_result(
            source.audit_id,
            AuditRow(
                record_id=source.record_id,
                row_id=source.source_row_id,
                text=source.text.strip(),
                status="skipped",
                error=reason,
            ),
        )

    def _detect_row(self, source: StoredSourceRow) -> AuditRow:
        started = time.perf_counter()
        row = AuditRow(
            record_id=source.record_id,
            row_id=source.source_row_id,
            text=source.text.strip(),
        )
        try:
            detected = self.detector.detect(row.text)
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
                    and detected.binary_confidence < self.settings.review_threshold
                )
                or (detected.used_llm and detected.parsed_ok is False)
            )
            row.review_status = "pending" if row.review_required else "not_required"
        except Exception as exc:
            row.status = "error"
            row.error = f"{type(exc).__name__}: {exc}"
            row.review_required = True
            row.review_status = "pending"
        row.elapsed_sec = time.perf_counter() - started
        return row

    def _update_progress(self, audit_id: str) -> None:
        rows = self.repository.list_rows(audit_id)
        processed = [row for row in rows if row.status != "pending"]
        self.repository.update_task(
            audit_id,
            processed_rows=len(processed),
            error_rows=sum(row.status == "error" for row in processed),
            review_count=sum(row.review_required and row.review_status == "pending" for row in processed),
        )

    @staticmethod
    def _metrics(rows: list[AuditRow], total_elapsed: float | None = None) -> AuditMetrics:
        processed = [row for row in rows if row.status != "pending"]
        valid = [row for row in processed if row.status == "ok"]
        categories = Counter(row.category for row in valid if row.category)
        elapsed = sum(row.elapsed_sec for row in valid) if total_elapsed is None else total_elapsed
        return AuditMetrics(
            total_rows=len(rows),
            valid_rows=len(valid),
            skipped_rows=sum(row.status == "skipped" for row in processed),
            error_rows=sum(row.status == "error" for row in processed),
            safe_count=sum(row.binary_label == "符合" for row in valid),
            violation_count=sum(row.binary_label == "违反" for row in valid),
            llm_call_count=sum(row.used_llm for row in valid),
            review_count=sum(row.review_required and row.review_status == "pending" for row in processed),
            reviewed_count=sum(row.review_status in {"confirmed", "overridden"} for row in processed),
            final_safe_count=sum(row.final_binary_label == "符合" for row in processed),
            final_violation_count=sum(row.final_binary_label == "违反" for row in processed),
            input_tokens=sum(row.input_tokens for row in valid),
            output_tokens=sum(row.output_tokens for row in valid),
            retry_count=sum(row.retry_count for row in valid),
            category_distribution=dict(categories),
            total_elapsed_sec=max(elapsed, 0.0),
            average_elapsed_sec=(sum(row.elapsed_sec for row in valid) / len(valid) if valid else 0.0),
        )

    def get_detail(self, audit_id: str) -> AuditDetail | None:
        task = self.repository.get_task(audit_id)
        if task is None:
            return None
        rows = self.repository.list_rows(audit_id)
        metrics = AuditMetrics.model_validate(task.metrics) if task.metrics else self._metrics(rows)
        base = f"/api/v1/audits/{audit_id}/artifacts"
        return AuditDetail(
            audit_id=task.audit_id,
            source_name=task.source_name,
            source_type=task.source_type,
            detector_mode=task.detector_mode,
            is_demo=task.is_demo,
            created_at=task.created_at,
            status=task.status,
            processed_rows=task.processed_rows,
            model_name=task.model_name,
            prompt_version=task.prompt_version,
            started_at=task.started_at,
            completed_at=task.completed_at,
            error_summary=task.error_summary,
            metrics=metrics,
            rows=rows,
            review_events=[
                event.model_dump(mode="json")
                for event in self.repository.list_task_review_events(audit_id)
            ],
            artifacts=ArtifactLinks(
                results_csv=f"{base}/results",
                metrics_json=f"{base}/metrics",
                report_md=f"{base}/report",
            ),
        )

    def list_summaries(self, limit: int = 20) -> list[AuditSummary]:
        summaries: list[AuditSummary] = []
        for task in self.repository.list_tasks(limit=limit):
            rows = self.repository.list_rows(task.audit_id)
            metrics = AuditMetrics.model_validate(task.metrics) if task.metrics else self._metrics(rows)
            summaries.append(
                AuditSummary(
                    audit_id=task.audit_id,
                    source_name=task.source_name,
                    source_type=task.source_type,
                    detector_mode=task.detector_mode,
                    is_demo=task.is_demo,
                    created_at=task.created_at,
                    status=task.status,
                    processed_rows=task.processed_rows,
                    model_name=task.model_name,
                    prompt_version=task.prompt_version,
                    metrics=metrics,
                )
            )
        return summaries

    def get_progress(self, audit_id: str) -> AuditProgress | None:
        task = self.repository.get_task(audit_id)
        if task is None:
            return None
        return AuditProgress(
            audit_id=task.audit_id,
            status=task.status,
            total_rows=task.total_rows,
            processed_rows=task.processed_rows,
            error_rows=task.error_rows,
            review_count=task.review_count,
            error_summary=task.error_summary,
        )

    def refresh_after_review(self, audit_id: str) -> None:
        task = self.repository.get_task(audit_id)
        if task is None:
            raise KeyError(f"Audit task not found: {audit_id}")
        rows = self.repository.list_rows(audit_id)
        metrics = self._metrics(rows, task.metrics.get("total_elapsed_sec") if task.metrics else None)
        self.repository.update_task(
            audit_id,
            review_count=metrics.review_count,
            metrics_json=metrics.model_dump(mode="json"),
        )
        detail = self.get_detail(audit_id)
        if detail is not None and detail.status in TERMINAL_STATUSES:
            self.storage.save(detail)
