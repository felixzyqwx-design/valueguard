from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.dependencies import AppContainer, get_container
from app.models import ReviewEvent, ReviewQueueItem, ReviewRequest


router = APIRouter(tags=["reviews"])


@router.get("/reviews", response_model=list[ReviewQueueItem])
def list_reviews(
    status_filter: str = Query(default="pending", alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    container: AppContainer = Depends(get_container),
) -> list[ReviewQueueItem]:
    try:
        return container.review_service.list_queue(status=status_filter, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/rows/{record_id}/reviews",
    response_model=ReviewEvent,
    status_code=status.HTTP_201_CREATED,
)
def review_row(
    record_id: str,
    payload: ReviewRequest,
    container: AppContainer = Depends(get_container),
) -> ReviewEvent:
    try:
        return container.review_service.review(record_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Audit row not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
