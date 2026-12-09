"""Response envelope, request metadata, and typed API errors.

Every JSON endpoint uses the envelope documented in `docs/API-CONTRACT.md`.
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse


class ApiError(Exception):
    """Raised by route handlers to produce a contract-compliant error."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: list[Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or []


ERROR_STATUS: dict[str, int] = {
    "INVALID_INPUT": 400,
    "UNAUTHORIZED": 401,
    "NOT_FOUND": 404,
    "VALIDATION_ERROR": 422,
    "RATE_LIMITED": 429,
    "QUOTA_EXCEEDED": 429,
    "INTERNAL_ERROR": 500,
    "AI_UNAVAILABLE": 503,
    "AI_TIMEOUT": 504,
}


def new_request_id() -> str:
    return f"req_{uuid.uuid4().hex[:20]}"


def utc_now_iso() -> str:
    return datetime.now(tz=timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def meta(request_id: str, started: float) -> dict[str, Any]:
    return {
        "request_id": request_id,
        "timestamp": utc_now_iso(),
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def success(data: Any, request_id: str, started: float) -> dict[str, Any]:
    return {
        "success": True,
        "data": data,
        "error": None,
        "meta": meta(request_id, started),
    }


def failure(
    code: str,
    message: str,
    request_id: str,
    started: float,
    details: list[Any] | None = None,
    status_code: int | None = None,
) -> JSONResponse:
    status = status_code or ERROR_STATUS.get(code, 500)
    return JSONResponse(
        status_code=status,
        content={
            "success": False,
            "data": None,
            "error": {
                "code": code,
                "message": message,
                "details": details or [],
            },
            "meta": meta(request_id, started),
        },
    )


def request_id_from(request: Request) -> str:
    return getattr(request.state, "request_id", None) or new_request_id()
