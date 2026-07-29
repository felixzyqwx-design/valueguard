from __future__ import annotations

from app.models import AuditRow, DetectionResult


def test_llm_detection_does_not_invent_confidence() -> None:
    result = DetectionResult(
        binary_label="符合",
        binary_confidence=None,
        confidence_source="none",
        reason="未发现明确风险。",
        model_name="deepseek-v4-flash",
        prompt_version="valueguard-llm-v1",
    )

    assert result.binary_confidence is None
    assert result.confidence_source == "none"


def test_audit_row_keeps_model_and_final_conclusions_separate() -> None:
    row = AuditRow(
        row_id="1",
        text="测试文本",
        binary_label="违反",
        category="社会安全",
        reason="模型判断",
        final_binary_label="符合",
        final_category="",
        final_reason="人工改判",
        review_status="overridden",
    )

    assert row.binary_label == "违反"
    assert row.final_binary_label == "符合"
    assert row.review_status == "overridden"
