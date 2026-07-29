from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from app.database import Database
from app.repositories import AuditRepository, NewTask, SourceRow


def make_repository(tmp_path: Path) -> AuditRepository:
    database = Database(tmp_path / "state" / "valueguard.db")
    database.migrate()
    return AuditRepository(database)


def task_fixture(status: str = "queued") -> NewTask:
    return NewTask(
        audit_id="audit-1",
        source_name="sample.csv",
        source_type="csv",
        detector_mode="llm",
        is_demo=False,
        status=status,
        total_rows=2,
        model_name="deepseek-v4-flash",
        prompt_version="valueguard-llm-v1",
        created_at=datetime.now(timezone.utc),
    )


def test_repository_persists_task_rows_and_progress(tmp_path: Path) -> None:
    repository = make_repository(tmp_path)
    repository.create_task(task_fixture())
    stored_rows = repository.add_source_rows(
        "audit-1",
        [
            SourceRow(source_row_id="A", position=1, text="第一条"),
            SourceRow(source_row_id="B", position=2, text="第二条"),
        ],
    )
    repository.update_task(
        "audit-1",
        status="running",
        processed_rows=1,
        error_rows=0,
        review_count=0,
    )

    restored = repository.get_task("audit-1")

    assert restored is not None
    assert restored.status == "running"
    assert restored.processed_rows == 1
    assert len(stored_rows) == 2
    assert len(repository.list_rows("audit-1")) == 2
    assert repository.list_pending_rows("audit-1")[0].source_row_id == "A"


def test_repository_survives_new_connection(tmp_path: Path) -> None:
    first = make_repository(tmp_path)
    first.create_task(task_fixture())

    second = make_repository(tmp_path)

    assert second.get_task("audit-1") is not None
    assert second.database.applied_migrations() == ["001_initial.sql"]


def test_running_tasks_are_interrupted_on_startup(tmp_path: Path) -> None:
    repository = make_repository(tmp_path)
    repository.create_task(task_fixture(status="running"))

    changed = repository.mark_stale_running_interrupted()

    assert changed == 1
    task = repository.get_task("audit-1")
    assert task is not None
    assert task.status == "interrupted"
    assert task.error_summary == "service restarted before task completion"


def test_repository_saves_and_restores_audit_result(tmp_path: Path) -> None:
    from app.models import AuditRow

    repository = make_repository(tmp_path)
    repository.create_task(task_fixture())
    stored = repository.add_source_rows(
        "audit-1",
        [SourceRow(source_row_id="1", position=1, text="存在风险的文本")],
    )[0]
    result = AuditRow(
        record_id=stored.record_id,
        row_id="1",
        text="存在风险的文本",
        status="ok",
        binary_label="违反",
        category="网络安全",
        reason="涉及网络风险",
        final_binary_label="违反",
        final_category="网络安全",
        final_reason="涉及网络风险",
        used_llm=True,
        parsed_ok=True,
        model_name="deepseek-v4-flash",
        prompt_version="valueguard-llm-v1",
    )

    repository.save_row_result("audit-1", result)
    restored = repository.list_rows("audit-1")[0]

    assert restored.record_id == stored.record_id
    assert restored.category == "网络安全"
    assert restored.final_binary_label == "违反"
