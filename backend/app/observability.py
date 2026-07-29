from __future__ import annotations

import json
import logging
import re
import time
import uuid
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.config import Settings


_BEARER_PATTERN = re.compile(r"(?i)Bearer\s+[^\s,;]+")
_KEY_PATTERN = re.compile(r"sk-[A-Za-z0-9_-]{8,}")


def redact(value: object, settings: Settings | None = None) -> str:
    text = str(value)
    if settings and settings.llm_api_key:
        text = text.replace(settings.llm_api_key, "[REDACTED]")
    text = _BEARER_PATTERN.sub("Bearer [REDACTED]", text)
    return _KEY_PATTERN.sub("[REDACTED]", text)


def emit_event(
    logger: logging.Logger,
    event: str,
    *,
    settings: Settings | None = None,
    level: int = logging.INFO,
    **fields: Any,
) -> None:
    payload = {"event": event}
    payload.update({name: redact(value, settings) for name, value in fields.items()})
    logger.log(level, json.dumps(payload, ensure_ascii=False, separators=(",", ":")))


class RequestContextMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, settings: Settings) -> None:
        super().__init__(app)
        self.settings = settings
        self.logger = logging.getLogger("valueguard.http")

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:
            emit_event(
                self.logger,
                "request_failed",
                settings=self.settings,
                level=logging.ERROR,
                request_id=request_id,
                method=request.method,
                path=request.url.path,
                error_type=type(exc).__name__,
                duration_ms=round((time.perf_counter() - started) * 1000, 2),
            )
            raise
        response.headers["X-Request-ID"] = request_id
        emit_event(
            self.logger,
            "request_completed",
            settings=self.settings,
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
        )
        return response
