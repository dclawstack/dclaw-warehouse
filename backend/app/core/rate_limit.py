"""In-memory per-client login throttle for brute-force protection.

A sliding-window limiter: if a single client accumulates `max_attempts`
*failed* login attempts within `window_seconds`, further attempts are
rejected with HTTP 429 until enough old failures age out of the window.
A successful login clears that client's failures immediately.

State is process-local (a plain dict), so it does not survive a restart
and is not shared across multiple workers/replicas. That is sufficient
for this single-process app; a multi-replica deployment would back this
with Redis (or similar) instead.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import Request

from app.core.config import settings


class LoginRateLimiter:
    def __init__(
        self,
        max_attempts: int,
        window_seconds: float,
        *,
        clock=time.monotonic,
    ) -> None:
        self._max = max_attempts
        self._window = window_seconds
        self._clock = clock
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _purge(self, key: str, now: float) -> deque[float]:
        bucket = self._failures[key]
        cutoff = now - self._window
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        return bucket

    def retry_after(self, key: str) -> float | None:
        """Seconds until `key` may try again, or None if it is not limited."""
        with self._lock:
            now = self._clock()
            bucket = self._purge(key, now)
            if len(bucket) < self._max:
                return None
            return max(0.0, self._window - (now - bucket[0]))

    def is_blocked(self, key: str) -> bool:
        return self.retry_after(key) is not None

    def register_failure(self, key: str) -> None:
        with self._lock:
            now = self._clock()
            bucket = self._purge(key, now)
            bucket.append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()


def client_key(request: Request) -> str:
    """Identify the caller for rate-limiting.

    Prefers the left-most `X-Forwarded-For` hop (the typical client address
    when running behind an ingress/reverse proxy), falling back to the direct
    peer. Note: `X-Forwarded-For` is client-settable, so this assumes a
    trusted proxy sits in front in production.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


login_rate_limiter = LoginRateLimiter(
    max_attempts=settings.login_rate_limit_attempts,
    window_seconds=settings.login_rate_limit_window_seconds,
)
