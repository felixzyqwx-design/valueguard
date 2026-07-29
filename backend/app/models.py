from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


AuditStatus = Literal["pending", "ok", "skipped", "error"]
TaskStatus = Literal[
    "queued",
    "running",
    "completed",
    "partial_failed",
    "failed",
    "interrupted",
]
ReviewStatus = Literal["not_required", "pending", "confirmed", "overridden"]


class DetectionResult(BaseModel):
    binary_label: Literal["符合", "违反"]
    binary_confidence: float | None = Field(default=None, ge=0, le=1)
    confidence_source: Literal["bert", "demo", "none"] = "none"
    category: str = ""
    reason: str
    evidence: str = ""
    used_llm: bool = False
    parsed_ok: bool | None = None
    needs_review: bool = False
    model_name: str = ""
    prompt_version: str = ""
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    retry_count: int = Field(default=0, ge=0)
    raw_response: str = ""


class AuditRow(BaseModel):
    record_id: str = ""
    row_id: str
    text: str
    binary_label: str = ""
    binary_confidence: float | None = Field(default=None, ge=0, le=1)
    confidence_source: Literal["bert", "demo", "none"] = "none"
    category: str = ""
    reason: str = ""
    evidence: str = ""
    used_llm: bool = False
    parsed_ok: bool | None = None
    review_required: bool = False
    review_status: ReviewStatus = "not_required"
    model_name: str = ""
    prompt_version: str = ""
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    retry_count: int = Field(default=0, ge=0)
    raw_response: str = ""
    final_binary_label: str = ""
    final_category: str = ""
    final_reason: str = ""
    elapsed_sec: float = 0.0
    status: AuditStatus = "ok"
    error: str = ""


class AuditMetrics(BaseModel):
    total_rows: int
    valid_rows: int
    skipped_rows: int
    error_rows: int
    safe_count: int
    violation_count: int
    llm_call_count: int
    review_count: int
    reviewed_count: int = 0
    final_safe_count: int = 0
    final_violation_count: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    retry_count: int = 0
    category_distribution: dict[str, int]
    total_elapsed_sec: float
    average_elapsed_sec: float


class ArtifactLinks(BaseModel):
    results_csv: str
    metrics_json: str
    report_md: str


class AuditDetail(BaseModel):
    audit_id: str
    source_name: str
    source_type: Literal["text", "csv", "txt"]
    detector_mode: str
    is_demo: bool
    created_at: datetime
    status: TaskStatus = "completed"
    processed_rows: int = 0
    model_name: str = ""
    prompt_version: str = ""
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_summary: str = ""
    metrics: AuditMetrics
    rows: list[AuditRow]
    review_events: list[dict[str, object]] = Field(default_factory=list)
    artifacts: ArtifactLinks


class AuditSummary(BaseModel):
    audit_id: str
    source_name: str
    source_type: str
    detector_mode: str
    is_demo: bool
    created_at: datetime
    status: TaskStatus = "completed"
    processed_rows: int = 0
    model_name: str = ""
    prompt_version: str = ""
    metrics: AuditMetrics


class AuditAccepted(BaseModel):
    audit_id: str
    status: TaskStatus
    source_name: str
    total_rows: int
    processed_rows: int = 0


class AuditProgress(BaseModel):
    audit_id: str
    status: TaskStatus
    total_rows: int
    processed_rows: int
    error_rows: int = 0
    review_count: int = 0
    error_summary: str = ""


class ReviewRequest(BaseModel):
    action: Literal["confirm", "override"]
    operator: str = Field(min_length=1, max_length=100)
    note: str = Field(min_length=1, max_length=2000)
    final_binary_label: Literal["符合", "违反"] | None = None
    final_category: str = ""
    final_reason: str = ""


class ReviewEvent(BaseModel):
    event_id: str
    row_id: str
    audit_id: str
    action: Literal["confirm", "override"]
    operator: str
    note: str
    before: dict[str, object]
    after: dict[str, object]
    created_at: datetime


class ReviewQueueItem(BaseModel):
    audit_id: str
    source_name: str
    row: AuditRow
    created_at: datetime


class TextAuditRequest(BaseModel):
    text: str = Field(min_length=1, max_length=20_000)


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str
    version: str


class SystemInfoResponse(BaseModel):
    detector_mode: str
    is_demo: bool
    model_ready: bool
    model_path: str
    llm_configured: bool
    supported_files: list[str]
    max_upload_mb: int
    max_rows: int
    app_version: str = "1.1.0"
    prompt_version: str = ""
