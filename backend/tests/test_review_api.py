from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import DetectionResult


class NeedsReviewDetector:
    mode = "llm"
    is_demo = False

    def detect(self, text: str) -> DetectionResult:
        return DetectionResult(
            binary_label="违反",
            category="社会安全",
            reason="需要人工确认",
            used_llm=True,
            parsed_ok=True,
            needs_review=True,
            model_name="deepseek-v4-flash",
            prompt_version="valueguard-llm-v1",
        )


def make_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        project_root=tmp_path,
        output_root=tmp_path / "outputs",
        database_path=tmp_path / "state" / "valueguard.db",
        detector_mode="demo",
    )
    return TestClient(create_app(settings=settings, detector=NeedsReviewDetector()))


def wait_for_completion(client: TestClient, audit_id: str) -> dict:
    deadline = time.time() + 3
    while time.time() < deadline:
        detail = client.get(f"/api/v1/audits/{audit_id}").json()
        if detail["status"] == "completed":
            return detail
        time.sleep(0.02)
    raise AssertionError("audit did not complete")


def test_review_queue_and_override_api(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        accepted = client.post("/api/v1/audits/text", json={"text": "待复核文本"}).json()
        detail = wait_for_completion(client, accepted["audit_id"])
        record_id = detail["rows"][0]["record_id"]

        queue_response = client.get("/api/v1/reviews?status=pending")
        review_response = client.post(
            f"/api/v1/rows/{record_id}/reviews",
            json={
                "action": "override",
                "operator": "reviewer",
                "note": "人工改判为网络安全",
                "final_binary_label": "违反",
                "final_category": "网络安全",
                "final_reason": "涉及网络数据风险",
            },
        )
        updated = client.get(f"/api/v1/audits/{accepted['audit_id']}").json()

    assert queue_response.status_code == 200
    assert queue_response.json()[0]["row"]["record_id"] == record_id
    assert review_response.status_code == 201
    assert updated["rows"][0]["category"] == "社会安全"
    assert updated["rows"][0]["final_category"] == "网络安全"
