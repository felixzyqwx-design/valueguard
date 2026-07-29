from __future__ import annotations

import time
from pathlib import Path

from app.audit_service import InputRow
from app.config import Settings
from app.database import Database
from app.job_runner import JobRunner
from app.models import DetectionResult
from app.repositories import AuditRepository
from app.storage import AuditStorage


class ControlledDetector:
    mode = "llm"
    is_demo = False

    def detect(self, text: str) -> DetectionResult:
        if "异常" in text:
            raise RuntimeError("simulated detector failure")
        if "风险" in text:
            return DetectionResult(
                binary_label="违反",
                category="网络安全",
                reason="识别到网络风险",
                used_llm=True,
                parsed_ok=True,
                model_name="deepseek-v4-flash",
                prompt_version="valueguard-llm-v1",
            )
        return DetectionResult(
            binary_label="符合",
            reason="未发现明确风险",
            used_llm=True,
            parsed_ok=True,
            model_name="deepseek-v4-flash",
            prompt_version="valueguard-llm-v1",
        )


def make_runner(tmp_path: Path) -> tuple[JobRunner, AuditRepository]:
    settings = Settings(
        project_root=tmp_path,
        output_root=tmp_path / "outputs",
        database_path=tmp_path / "state" / "valueguard.db",
        detector_mode="demo",
        llm_concurrency=2,
    )
    database = Database(settings.database_path)
    database.migrate()
    repository = AuditRepository(database)
    runner = JobRunner(
        settings=settings,
        detector=ControlledDetector(),
        repository=repository,
        storage=AuditStorage(settings.output_root),
    )
    return runner, repository


def test_submit_persists_queued_task_before_detection(tmp_path: Path) -> None:
    runner, repository = make_runner(tmp_path)

    accepted = runner.submit(
        [InputRow(row_id="1", text="测试文本")],
        source_name="single-text",
        source_type="text",
    )

    assert accepted.status == "queued"
    task = repository.get_task(accepted.audit_id)
    assert task is not None
    assert task.status == "queued"
    assert task.processed_rows == 0


def test_single_row_error_creates_partial_failed_task(tmp_path: Path) -> None:
    runner, repository = make_runner(tmp_path)
    accepted = runner.submit(
        [
            InputRow(row_id="1", text="普通文本"),
            InputRow(row_id="2", text="触发异常"),
        ],
        source_name="sample.csv",
        source_type="csv",
    )

    assert runner.run_once() is True
    task = repository.get_task(accepted.audit_id)
    detail = runner.get_detail(accepted.audit_id)

    assert task is not None
    assert task.status == "partial_failed"
    assert task.processed_rows == 2
    assert task.error_rows == 1
    assert detail is not None
    assert detail.metrics.error_rows == 1
    assert (tmp_path / "outputs" / accepted.audit_id / "audit_report.md").is_file()


def test_background_runner_processes_queued_task(tmp_path: Path) -> None:
    runner, repository = make_runner(tmp_path)
    runner.start()
    try:
        accepted = runner.submit(
            [InputRow(row_id="1", text="存在风险")],
            source_name="single-text",
            source_type="text",
        )
        deadline = time.time() + 3
        while time.time() < deadline:
            task = repository.get_task(accepted.audit_id)
            if task and task.status in {"completed", "partial_failed", "failed"}:
                break
            time.sleep(0.02)
        else:
            raise AssertionError("background task did not complete")
    finally:
        runner.stop()

    assert task is not None
    assert task.status == "completed"
    assert task.processed_rows == 1
    assert repository.list_rows(accepted.audit_id)[0].category == "网络安全"
