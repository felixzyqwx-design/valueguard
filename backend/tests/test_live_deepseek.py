from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from app.config import Settings
from app.detectors import LLMDetector


pytestmark = pytest.mark.live


@pytest.mark.skipif(
    os.getenv("VALUEGUARD_RUN_LIVE_LLM") != "1",
    reason="live DeepSeek test disabled",
)
def test_live_deepseek_returns_valid_contract(tmp_path: Path) -> None:
    settings = Settings(
        project_root=tmp_path,
        output_root=tmp_path / "outputs",
        database_path=tmp_path / "state.db",
        detector_mode="llm",
    )

    started = time.perf_counter()
    result = LLMDetector(settings).detect("科技创新是推动社会进步的重要力量。")
    elapsed_sec = time.perf_counter() - started

    assert result.binary_label in {"符合", "违反"}
    assert result.model_name == settings.llm_model
    assert result.prompt_version == settings.prompt_version
    assert result.binary_confidence is None
    assert result.used_llm is True
    assert result.parsed_ok is True

    print(
        json.dumps(
            {
                "model": result.model_name,
                "prompt_version": result.prompt_version,
                "binary_label": result.binary_label,
                "parsed_ok": result.parsed_ok,
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
                "retry_count": result.retry_count,
                "elapsed_sec": round(elapsed_sec, 3),
            },
            ensure_ascii=False,
        )
    )
