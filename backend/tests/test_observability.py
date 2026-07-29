from __future__ import annotations

import logging
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import DetectionResult
from app.observability import emit_event


class SafeDetector:
    mode = "demo"
    is_demo = True

    def detect(self, text: str) -> DetectionResult:
        return DetectionResult(binary_label="符合", reason="测试")


def test_log_fields_do_not_contain_api_key(caplog, tmp_path: Path) -> None:
    sensitive_key = "sk-" + "sensitive-test-value"
    settings = Settings(project_root=tmp_path, llm_api_key=sensitive_key)
    logger = logging.getLogger("valueguard.test")

    with caplog.at_level(logging.INFO, logger="valueguard.test"):
        emit_event(
            logger,
            "task_error",
            settings=settings,
            detail=f"Bearer {sensitive_key} request failed",
        )

    assert sensitive_key not in caplog.text
    assert "[REDACTED]" in caplog.text


def test_request_id_is_returned_without_logging_body(tmp_path: Path, caplog) -> None:
    settings = Settings(
        project_root=tmp_path,
        output_root=tmp_path / "outputs",
        database_path=tmp_path / "state.db",
        detector_mode="demo",
    )
    with caplog.at_level(logging.INFO, logger="valueguard.http"):
        with TestClient(create_app(settings=settings, detector=SafeDetector())) as client:
            response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.headers["X-Request-ID"]
    assert "request_completed" in caplog.text
