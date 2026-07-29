from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import DetectionResult


class FakeDetector:
    mode = "test-task1"
    is_demo = False

    def detect(self, text: str) -> DetectionResult:
        if "风险" in text:
            return DetectionResult(
                binary_label="违反",
                binary_confidence=0.97,
                category="网络安全",
                reason="测试检测器识别到网络风险。",
                used_llm=True,
                parsed_ok=True,
            )
        return DetectionResult(
            binary_label="符合",
            binary_confidence=0.95,
            reason="测试检测器未发现风险。",
        )


def make_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        project_root=tmp_path,
        output_root=tmp_path / "outputs",
        database_path=tmp_path / "state" / "valueguard.db",
        detector_mode="demo",
        task1_cli_path=tmp_path / "ideology_cli.py",
        bert_model_dir=tmp_path / "model",
        train_csv=tmp_path / "train.csv",
    )
    return TestClient(create_app(settings=settings, detector=FakeDetector()))


def wait_for_audit(client: TestClient, audit_id: str) -> dict:
    deadline = time.time() + 3
    while time.time() < deadline:
        response = client.get(f"/api/v1/audits/{audit_id}")
        if response.status_code == 200 and response.json()["status"] in {
            "completed",
            "partial_failed",
            "failed",
        }:
            return response.json()
        time.sleep(0.02)
    raise AssertionError("audit did not reach a terminal state")


def test_health_and_system_info(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        health = client.get("/api/v1/health")
        info = client.get("/api/v1/system/info")

    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert info.status_code == 200
    assert info.json()["detector_mode"] == "test-task1"
    assert info.json()["is_demo"] is False
    assert info.json()["supported_files"] == [".csv", ".txt"]


def test_text_audit_can_be_retrieved_and_listed(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        created = client.post("/api/v1/audits/text", json={"text": "该应用存在数据泄露风险。"})
        audit_id = created.json()["audit_id"]
        fetched_body = wait_for_audit(client, audit_id)
        fetched = client.get(f"/api/v1/audits/{audit_id}")
        listed = client.get("/api/v1/audits")

    assert created.status_code == 202
    assert created.json()["status"] == "queued"
    assert fetched.status_code == 200
    assert fetched_body["rows"][0]["category"] == "网络安全"
    assert listed.status_code == 200
    assert listed.json()[0]["audit_id"] == audit_id


def test_csv_upload_returns_skip_and_violation_metrics(tmp_path: Path) -> None:
    csv_bytes = "id,text\n1,科技创新推动社会进步。\n2,\n3,该应用存在数据泄露风险。\n".encode("utf-8")
    with make_client(tmp_path) as client:
        response = client.post(
            "/api/v1/audits/files",
            files={"file": ("sample.csv", csv_bytes, "text/csv")},
        )
        detail = wait_for_audit(client, response.json()["audit_id"])

    assert response.status_code == 202
    assert detail["metrics"]["total_rows"] == 3
    assert detail["metrics"]["skipped_rows"] == 1
    assert detail["metrics"]["violation_count"] == 1


def test_upload_rejects_unsupported_extension(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        response = client.post(
            "/api/v1/audits/files",
            files={"file": ("sample.xlsx", b"not-a-sheet", "application/octet-stream")},
        )

    assert response.status_code == 400
    assert "CSV or TXT" in response.json()["detail"]


def test_report_artifact_can_be_downloaded(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        created = client.post("/api/v1/audits/text", json={"text": "普通合规文本。"})
        audit_id = created.json()["audit_id"]
        wait_for_audit(client, audit_id)
        response = client.get(f"/api/v1/audits/{audit_id}/artifacts/report")

    assert response.status_code == 200
    assert "text/markdown" in response.headers["content-type"]
    assert "ValueGuard" in response.text


def test_missing_audit_returns_404(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        response = client.get("/api/v1/audits/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404
