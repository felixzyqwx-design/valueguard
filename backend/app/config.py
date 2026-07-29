from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _split_csv(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    project_root: Path = field(default_factory=_project_root)
    app_name: str = "ValueGuard 文本价值安全审计平台"
    app_version: str = "1.1.0"
    api_prefix: str = "/api/v1"
    detector_mode: str = field(
        default_factory=lambda: os.getenv("VALUEGUARD_DETECTOR_MODE", "demo").strip().lower()
    )
    output_root: Path = field(
        default_factory=lambda: Path(
            os.getenv("VALUEGUARD_OUTPUT_ROOT", str(_project_root() / "outputs"))
        ).resolve()
    )
    database_path: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "VALUEGUARD_DATABASE_PATH",
                str(_project_root() / "state" / "valueguard.db"),
            )
        ).resolve()
    )
    task1_cli_path: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "VALUEGUARD_TASK1_CLI",
                str(_project_root() / "integrations" / "ideology_cli.py"),
            )
        ).resolve()
    )
    bert_model_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "IDEOLOGY_BERT_MODEL_DIR",
                str(_project_root() / "models" / "bert_value_binary"),
            )
        ).resolve()
    )
    train_csv: Path = field(
        default_factory=lambda: Path(
            os.getenv("IDEOLOGY_TRAIN_CSV", str(_project_root() / "data" / "train.csv"))
        ).resolve()
    )
    max_upload_mb: int = field(
        default_factory=lambda: int(os.getenv("VALUEGUARD_MAX_UPLOAD_MB", "10"))
    )
    max_rows: int = field(
        default_factory=lambda: int(os.getenv("VALUEGUARD_MAX_ROWS", "5000"))
    )
    review_threshold: float = field(
        default_factory=lambda: float(os.getenv("VALUEGUARD_REVIEW_THRESHOLD", "0.75"))
    )
    llm_api_key: str = field(
        default_factory=lambda: (
            os.getenv("LLM_API_KEY")
            or os.getenv("DEEPSEEK_API_KEY")
            or os.getenv("OPENAI_API_KEY")
            or ""
        ),
        repr=False,
    )
    llm_base_url: str = field(
        default_factory=lambda: os.getenv("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
    )
    llm_model: str = field(
        default_factory=lambda: os.getenv("LLM_MODEL", "deepseek-v4-flash").strip()
    )
    llm_timeout_sec: float = field(
        default_factory=lambda: float(os.getenv("VALUEGUARD_LLM_TIMEOUT_SEC", "60"))
    )
    llm_max_retries: int = field(
        default_factory=lambda: int(os.getenv("VALUEGUARD_LLM_MAX_RETRIES", "2"))
    )
    llm_concurrency: int = field(
        default_factory=lambda: int(os.getenv("VALUEGUARD_LLM_CONCURRENCY", "2"))
    )
    prompt_version: str = field(
        default_factory=lambda: os.getenv("VALUEGUARD_PROMPT_VERSION", "valueguard-llm-v1").strip()
    )
    keep_raw_response: bool = field(
        default_factory=lambda: _env_bool("VALUEGUARD_KEEP_RAW_RESPONSE", True)
    )
    job_poll_interval_sec: float = field(
        default_factory=lambda: float(os.getenv("VALUEGUARD_JOB_POLL_INTERVAL_SEC", "0.25"))
    )
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: _split_csv(
            os.getenv(
                "VALUEGUARD_CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173",
            )
        )
    )

    def __post_init__(self) -> None:
        if self.detector_mode not in {"demo", "llm", "task1", "auto"}:
            raise ValueError("VALUEGUARD_DETECTOR_MODE must be demo, llm, task1, or auto")
        if self.max_upload_mb <= 0 or self.max_rows <= 0:
            raise ValueError("Upload and row limits must be positive")
        if not 0 < self.review_threshold < 1:
            raise ValueError("VALUEGUARD_REVIEW_THRESHOLD must be between 0 and 1")
        if self.llm_timeout_sec <= 0:
            raise ValueError("VALUEGUARD_LLM_TIMEOUT_SEC must be positive")
        if self.llm_max_retries < 0:
            raise ValueError("VALUEGUARD_LLM_MAX_RETRIES cannot be negative")
        if self.llm_concurrency <= 0:
            raise ValueError("VALUEGUARD_LLM_CONCURRENCY must be positive")
        if self.job_poll_interval_sec <= 0:
            raise ValueError("VALUEGUARD_JOB_POLL_INTERVAL_SEC must be positive")


def get_settings() -> Settings:
    return Settings()
