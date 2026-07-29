from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import AppContainer, get_container
from app.detectors import llm_configured, task1_ready
from app.models import HealthResponse, SystemInfoResponse


router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health(container: AppContainer = Depends(get_container)) -> HealthResponse:
    return HealthResponse(
        service=container.settings.app_name,
        version=container.settings.app_version,
    )


@router.get("/system/info", response_model=SystemInfoResponse)
def system_info(container: AppContainer = Depends(get_container)) -> SystemInfoResponse:
    settings = container.settings
    return SystemInfoResponse(
        detector_mode=container.detector.mode,
        is_demo=container.detector.is_demo,
        model_ready=task1_ready(settings),
        model_path=str(settings.bert_model_dir),
        llm_configured=llm_configured(settings),
        supported_files=[".csv", ".txt"],
        max_upload_mb=settings.max_upload_mb,
        max_rows=settings.max_rows,
        app_version=settings.app_version,
        prompt_version=settings.prompt_version,
    )
