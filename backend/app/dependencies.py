from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request

from app.audit_service import AuditService
from app.config import Settings
from app.detectors import Detector
from app.job_runner import JobRunner
from app.repositories import AuditRepository
from app.review_service import ReviewService
from app.storage import AuditStorage


@dataclass(frozen=True)
class AppContainer:
    settings: Settings
    detector: Detector
    storage: AuditStorage
    audit_service: AuditService
    repository: AuditRepository
    job_runner: JobRunner
    review_service: ReviewService


def get_container(request: Request) -> AppContainer:
    return request.app.state.container
