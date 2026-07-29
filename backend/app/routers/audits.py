from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse

from app.audit_service import InputRow, parse_upload
from app.dependencies import AppContainer, get_container
from app.models import AuditAccepted, AuditDetail, AuditProgress, AuditSummary, TextAuditRequest


router = APIRouter(prefix="/audits", tags=["audits"])


@router.get("", response_model=list[AuditSummary])
def list_audits(
    limit: int = Query(default=20, ge=1, le=100),
    container: AppContainer = Depends(get_container),
) -> list[AuditSummary]:
    return container.job_runner.list_summaries(limit=limit)


@router.post("/text", response_model=AuditAccepted, status_code=status.HTTP_202_ACCEPTED)
def audit_text(
    payload: TextAuditRequest,
    container: AppContainer = Depends(get_container),
) -> AuditAccepted:
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="Text cannot be blank")
    return container.job_runner.submit(
        [InputRow(row_id="1", text=text)],
        source_name="single-text",
        source_type="text",
    )


@router.post("/files", response_model=AuditAccepted, status_code=status.HTTP_202_ACCEPTED)
async def audit_file(
    file: UploadFile = File(...),
    container: AppContainer = Depends(get_container),
) -> AuditAccepted:
    filename = file.filename or "upload"
    content = await file.read(container.settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > container.settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {container.settings.max_upload_mb} MB",
        )
    try:
        rows, source_type = parse_upload(
            content,
            filename=filename,
            max_rows=container.settings.max_rows,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return container.job_runner.submit(rows, source_name=filename, source_type=source_type)


@router.get("/{audit_id}", response_model=AuditDetail)
def get_audit(
    audit_id: str,
    container: AppContainer = Depends(get_container),
) -> AuditDetail:
    detail = container.job_runner.get_detail(audit_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Audit not found")
    return detail


@router.get("/{audit_id}/progress", response_model=AuditProgress)
def get_audit_progress(
    audit_id: str,
    container: AppContainer = Depends(get_container),
) -> AuditProgress:
    progress = container.job_runner.get_progress(audit_id)
    if progress is None:
        raise HTTPException(status_code=404, detail="Audit not found")
    return progress


@router.get("/{audit_id}/artifacts/{artifact}")
def download_artifact(
    audit_id: str,
    artifact: str,
    container: AppContainer = Depends(get_container),
) -> FileResponse:
    try:
        path = container.storage.artifact_path(audit_id, artifact)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Artifact not found") from exc
    if path is None:
        raise HTTPException(status_code=404, detail="Artifact not found")
    media_types = {
        "results": "text/csv; charset=utf-8",
        "metrics": "application/json; charset=utf-8",
        "report": "text/markdown; charset=utf-8",
    }
    return FileResponse(path, filename=path.name, media_type=media_types[artifact])
