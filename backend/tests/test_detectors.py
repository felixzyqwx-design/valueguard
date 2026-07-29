from __future__ import annotations

from pathlib import Path

from app.config import Settings
from app.detectors import DemoDetector, LLMDetector, create_detector
from app.models import DetectionResult


class FakeLLMClient:
    def detect(self, text: str) -> DetectionResult:
        return DetectionResult(
            binary_label="符合",
            reason=f"已检测：{text}",
            used_llm=True,
            parsed_ok=True,
            model_name="deepseek-v4-flash",
            prompt_version="valueguard-llm-v1",
        )


def settings(tmp_path: Path, mode: str = "llm", key: str = "sk-test") -> Settings:
    return Settings(
        project_root=tmp_path,
        output_root=tmp_path / "outputs",
        database_path=tmp_path / "state.db",
        detector_mode=mode,
        llm_api_key=key,
    )


def test_llm_detector_exposes_real_mode_without_confidence(tmp_path: Path) -> None:
    detector = LLMDetector(settings(tmp_path), client=FakeLLMClient())

    result = detector.detect("普通文本")

    assert detector.mode == "llm"
    assert detector.is_demo is False
    assert result.binary_confidence is None
    assert result.used_llm is True


def test_factory_selects_llm_mode(tmp_path: Path) -> None:
    detector = create_detector(settings(tmp_path))

    assert isinstance(detector, LLMDetector)


def test_demo_detector_can_demonstrate_review_workflow() -> None:
    result = DemoDetector().detect("这是一条需要人工复核的风险文本")

    assert result.needs_review is True
    assert result.binary_confidence == 0.62
