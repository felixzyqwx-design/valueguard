from __future__ import annotations

import json
from pathlib import Path

from app.audit_service import AuditService, InputRow, parse_upload
from app.models import DetectionResult
from app.storage import AuditStorage


class FakeDetector:
    mode = "fake-task1"
    is_demo = False

    def detect(self, text: str) -> DetectionResult:
        if "风险" in text:
            return DetectionResult(
                binary_label="违反",
                binary_confidence=0.94,
                category="网络安全",
                reason="涉及敏感数据与网络风险。",
                used_llm=True,
                parsed_ok=True,
            )
        return DetectionResult(
            binary_label="符合",
            binary_confidence=0.91,
            reason="未发现明显风险。",
        )


class UncertainDetector:
    mode = "fake-task1"
    is_demo = False

    def detect(self, text: str) -> DetectionResult:
        return DetectionResult(
            binary_label="符合",
            binary_confidence=0.61,
            reason="置信度不足。",
        )


def make_service(tmp_path: Path) -> AuditService:
    return AuditService(detector=FakeDetector(), storage=AuditStorage(tmp_path))


def test_audit_skips_empty_and_duplicate_rows_and_counts_llm_calls(tmp_path: Path) -> None:
    service = make_service(tmp_path)

    detail = service.audit_rows(
        [
            InputRow(row_id="1", text="科技创新推动社会进步。"),
            InputRow(row_id="2", text="  "),
            InputRow(row_id="3", text="该应用存在数据泄露风险。"),
            InputRow(row_id="4", text="该应用存在数据泄露风险。"),
        ],
        source_name="case.csv",
        source_type="csv",
    )

    assert detail.metrics.total_rows == 4
    assert detail.metrics.valid_rows == 2
    assert detail.metrics.skipped_rows == 2
    assert detail.metrics.error_rows == 0
    assert detail.metrics.safe_count == 1
    assert detail.metrics.violation_count == 1
    assert detail.metrics.llm_call_count == 1
    assert detail.metrics.category_distribution == {"网络安全": 1}
    assert detail.rows[1].error == "empty text"
    assert detail.rows[3].error == "duplicated text"


def test_audit_persists_csv_metrics_report_and_detail(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    detail = service.audit_text("该应用存在数据泄露风险。")
    task_dir = tmp_path / detail.audit_id

    assert (task_dir / "audit_results.csv").is_file()
    assert (task_dir / "audit_metrics.json").is_file()
    assert (task_dir / "audit_report.md").is_file()
    assert (task_dir / "audit_detail.json").is_file()

    metrics = json.loads((task_dir / "audit_metrics.json").read_text(encoding="utf-8"))
    report = (task_dir / "audit_report.md").read_text(encoding="utf-8")
    assert metrics["violation_count"] == 1
    assert "网络安全" in report
    assert "该应用存在数据泄露风险" in report


def test_parse_csv_detects_content_column_and_preserves_ids() -> None:
    rows, source_type = parse_upload(
        "id,content\nA,第一条文本\nB,第二条文本\n".encode("utf-8"),
        filename="input.csv",
        max_rows=10,
    )

    assert source_type == "csv"
    assert [row.row_id for row in rows] == ["A", "B"]
    assert [row.text for row in rows] == ["第一条文本", "第二条文本"]


def test_parse_txt_keeps_blank_lines_for_skip_metrics() -> None:
    rows, source_type = parse_upload(
        "第一条文本\n\n第二条文本\n".encode("utf-8"),
        filename="input.txt",
        max_rows=10,
    )

    assert source_type == "txt"
    assert len(rows) == 3
    assert rows[1].text == ""


def test_parse_upload_rejects_unsupported_extension() -> None:
    try:
        parse_upload(b"text", filename="input.xlsx", max_rows=10)
    except ValueError as exc:
        assert "CSV or TXT" in str(exc)
    else:
        raise AssertionError("Unsupported extension should fail")


def test_parse_upload_rejects_excess_rows() -> None:
    try:
        parse_upload(b"a\nb\nc\n", filename="input.txt", max_rows=2)
    except ValueError as exc:
        assert "2" in str(exc)
    else:
        raise AssertionError("Excess rows should fail")


def test_low_confidence_result_is_routed_to_human_review(tmp_path: Path) -> None:
    service = AuditService(
        detector=UncertainDetector(),
        storage=AuditStorage(tmp_path),
        review_threshold=0.75,
    )

    detail = service.audit_text("存在语义不确定性的文本。")

    assert detail.rows[0].review_required is True
    assert detail.metrics.review_count == 1
