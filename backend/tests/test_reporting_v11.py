from __future__ import annotations

from datetime import datetime, timezone

from app.models import ArtifactLinks, AuditDetail, AuditMetrics, AuditRow
from app.reporting import build_markdown_report


def test_report_distinguishes_model_and_final_conclusions() -> None:
    detail = AuditDetail(
        audit_id="00000000-0000-0000-0000-000000000001",
        source_name="sample.csv",
        source_type="csv",
        detector_mode="llm",
        is_demo=False,
        created_at=datetime.now(timezone.utc),
        status="completed",
        processed_rows=1,
        model_name="deepseek-v4-flash",
        prompt_version="valueguard-llm-v1",
        metrics=AuditMetrics(
            total_rows=1,
            valid_rows=1,
            skipped_rows=0,
            error_rows=0,
            safe_count=0,
            violation_count=1,
            llm_call_count=1,
            review_count=0,
            reviewed_count=1,
            final_safe_count=0,
            final_violation_count=1,
            input_tokens=20,
            output_tokens=10,
            retry_count=0,
            category_distribution={"社会安全": 1},
            total_elapsed_sec=1.2,
            average_elapsed_sec=1.2,
        ),
        rows=[
            AuditRow(
                record_id="row-1",
                row_id="1",
                text="测试文本",
                binary_label="违反",
                category="社会安全",
                reason="模型原始判断",
                final_binary_label="违反",
                final_category="网络安全",
                final_reason="人工复核结论",
                review_status="overridden",
            )
        ],
        review_events=[
            {
                "action": "override",
                "operator": "reviewer",
                "note": "人工调整类别",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        ],
        artifacts=ArtifactLinks(results_csv="x", metrics_json="y", report_md="z"),
    )

    report = build_markdown_report(detail)

    assert "模型原始结论" in report
    assert "人工最终结论" in report
    assert "deepseek-v4-flash" in report
    assert "valueguard-llm-v1" in report
    assert "reviewer" in report
    assert "社会安全" in report and "网络安全" in report
