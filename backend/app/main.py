from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.audit_service import AuditService
from app.config import Settings, get_settings
from app.database import Database
from app.dependencies import AppContainer
from app.detectors import Detector, create_detector
from app.job_runner import JobRunner
from app.observability import RequestContextMiddleware
from app.repositories import AuditRepository
from app.review_service import ReviewService
from app.routers import audits, health, reviews
from app.storage import AuditStorage


def create_app(settings: Settings | None = None, detector: Detector | None = None) -> FastAPI:
    settings = settings or get_settings()
    detector = detector or create_detector(settings)
    storage = AuditStorage(settings.output_root)
    database = Database(settings.database_path)
    database.migrate()
    repository = AuditRepository(database)
    audit_service = AuditService(
        detector=detector,
        storage=storage,
        review_threshold=settings.review_threshold,
    )
    job_runner = JobRunner(
        settings=settings,
        detector=detector,
        repository=repository,
        storage=storage,
    )
    review_service = ReviewService(repository, on_reviewed=job_runner.refresh_after_review)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        job_runner.start()
        try:
            yield
        finally:
            job_runner.stop()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="面向中文 CSV/TXT 与单条文本的可追溯价值安全审计 API。",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )
    app.state.container = AppContainer(
        settings=settings,
        detector=detector,
        storage=storage,
        audit_service=audit_service,
        repository=repository,
        job_runner=job_runner,
        review_service=review_service,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(RequestContextMiddleware, settings=settings)
    app.include_router(health.router, prefix=settings.api_prefix)
    app.include_router(audits.router, prefix=settings.api_prefix)
    app.include_router(reviews.router, prefix=settings.api_prefix)
    return app


app = create_app()
