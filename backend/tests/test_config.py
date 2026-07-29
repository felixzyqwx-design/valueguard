from __future__ import annotations

from pathlib import Path

import pytest

from app.config import Settings


def test_settings_accept_llm_mode_and_runtime_options(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("VALUEGUARD_DETECTOR_MODE", "llm")
    monkeypatch.setenv("VALUEGUARD_DATABASE_PATH", str(tmp_path / "state" / "valueguard.db"))
    monkeypatch.setenv("LLM_MODEL", "deepseek-v4-flash")
    monkeypatch.setenv("VALUEGUARD_LLM_MAX_RETRIES", "2")

    settings = Settings(project_root=tmp_path)

    assert settings.detector_mode == "llm"
    assert settings.database_path == (tmp_path / "state" / "valueguard.db").resolve()
    assert settings.llm_model == "deepseek-v4-flash"
    assert settings.llm_max_retries == 2


def test_settings_reject_invalid_llm_runtime_values(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("VALUEGUARD_LLM_CONCURRENCY", "0")

    with pytest.raises(ValueError, match="CONCURRENCY"):
        Settings(project_root=tmp_path)
