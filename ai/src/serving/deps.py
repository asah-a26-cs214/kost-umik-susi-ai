"""Shared FastAPI dependencies: settings, internal auth, and rate limiting."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Annotated

from fastapi import Depends, Header, Request

from ai.config import Settings, load_settings
from ai.src.serving.envelope import ApiError


def get_settings() -> Settings:
    return load_settings()


SettingsDep = Annotated[Settings, Depends(get_settings)]


def require_internal_key(
    settings: SettingsDep,
    x_internal_key: Annotated[str | None, Header(alias="X-Internal-Key")] = None,
) -> None:
    """Enforce the optional server-to-server key.

    The service stays usable in local demo mode when INTERNAL_API_KEY is empty.
    """

    if not settings.internal_api_key:
        return
    if x_internal_key != settings.internal_api_key:
        raise ApiError("UNAUTHORIZED", "X-Internal-Key tidak valid.", 401)


class RateLimiter:
    """Small in-memory sliding-window limiter.

    Suitable for a single-process demo. Production should move this to Redis or
    the API gateway. The limiter never stores message content.
    """

    def __init__(self, per_minute: int) -> None:
        self.per_minute = max(1, per_minute)
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            if len(self._hits) > 1000:
                stale_keys = [
                    k for k, q in self._hits.items() if not q or q[-1] < cutoff
                ]
                for stale_key in stale_keys:
                    del self._hits[stale_key]
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.per_minute:
                raise ApiError(
                    "RATE_LIMITED",
                    "Terlalu banyak permintaan. Coba lagi sebentar.",
                    429,
                )
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


_LIMITER: RateLimiter | None = None
_LIMITER_LOCK = threading.Lock()


def get_rate_limiter(settings: SettingsDep) -> RateLimiter:
    global _LIMITER
    with _LIMITER_LOCK:
        if _LIMITER is None or _LIMITER.per_minute != max(1, settings.rate_limit_per_minute):
            _LIMITER = RateLimiter(settings.rate_limit_per_minute)
        return _LIMITER


def client_key(
    request: Request,
    session_id: str | None = None,
    trusted_proxy: bool = False,
) -> str:
    if trusted_proxy and session_id:
        return f"session:{session_id}"
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return f"ip:{forwarded.split(',')[0].strip()}"
    return f"ip:{request.client.host if request.client else 'unknown'}"


def rate_limit(
    request: Request,
    settings: SettingsDep,
    session_id: str | None = None,
) -> None:
    internal_key = request.headers.get("x-internal-key")
    trusted_proxy = bool(settings.internal_api_key and internal_key == settings.internal_api_key)
    get_rate_limiter(settings).check(client_key(request, session_id, trusted_proxy=trusted_proxy))
