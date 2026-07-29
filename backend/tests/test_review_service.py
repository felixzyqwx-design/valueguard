from __future__ import annotations

from pathlib import Path

import pytest

from app.database import Database
from app.models import AuditRow, ReviewRequest
from app.repositories import AuditRepository, NewTask, SourceRow
from app.review_service import ReviewService


def make_service(tmp_path: Path) -> tuple[ReviewService, AuditRepository, str]:
    database = Database(tmp_path / "valueguard.db")
    database.migrate()
    repository = AuditRepository(database)
    repository.create_task(
        NewTask(
            audit_id="audit-1",
            source_name="single-text",
            source_type="text",
            detector_mode="llm",
            is_demo=False,
            status="completed",
            total_rows=1,
        )
    )
    stored = repository.add_source_rows(
        "audit-1",
        [SourceRow(source_row_id="1", position=1, text="存在不确定风险")],
    )[0]
    repository.save_row_result(
        "audit-1",
        AuditRow(
            record_id=stored.record_id,
            row_id="1",
            text="存在不确定风险",
            status="ok",
            binary_label="违反",
            category="社会安全",
            reason="模型原始判断",
            review_required=True,
            review_status="pending",
            final_binary_label="违反",
            final_category="社会安全",
            final_reason="模型原始判断",
        ),
    )
    return ReviewService(repository), repository, stored.record_id


def test_override_keeps_model_result_and_appends_event(tmp_path: Path) -> None:
    service, repository, record_id = make_service(tmp_path)
    before = repository.get_row(record_id)
    assert before is not None

    event = service.review(
        record_id,
        ReviewRequest(
            action="override",
            operator="reviewer",
            note="人工复核后调整类别",
            final_binary_label="违反",
            final_category="网络安全",
            final_reason="涉及网络数据风险",
        ),
    )
    after = repository.get_row(record_id)

    assert after is not None
    assert after.row.category == before.row.category == "社会安全"
    assert after.row.final_category == "网络安全"
    assert after.row.review_status == "overridden"
    assert event.action == "override"
    assert len(repository.list_review_events(record_id)) == 1


def test_confirm_copies_model_conclusion_to_final_fields(tmp_path: Path) -> None:
    service, repository, record_id = make_service(tmp_path)

    service.review(
        record_id,
        ReviewRequest(action="confirm", operator="审核员", note="确认模型结论"),
    )
    after = repository.get_row(record_id)

    assert after is not None
    assert after.row.final_binary_label == "违反"
    assert after.row.final_category == "社会安全"
    assert after.row.review_status == "confirmed"
    assert after.row.review_required is False


def test_override_violation_requires_known_category(tmp_path: Path) -> None:
    service, _, record_id = make_service(tmp_path)

    with pytest.raises(ValueError, match="category"):
        service.review(
            record_id,
            ReviewRequest(
                action="override",
                operator="审核员",
                note="调整结论",
                final_binary_label="违反",
                final_category="其它类别",
            ),
        )
