"""Concurrency-safe per-user RPM rate limiter."""
from __future__ import annotations

import asyncio
import time
from collections import deque

from app.errors import ApiError


class UserRateLimiter:
    """Fixed-60-second sliding window RPM limiter per authenticated user."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._buckets: dict[str, deque[float]] = {}

    async def check_and_consume(self, user_id: str, limit: int) -> int:
        if limit <= 0:
            raise ApiError(429, "RATE_LIMITED", "Rate limit exceeded. Please retry shortly.")
        now = time.monotonic()
        cutoff = now - 60.0
        async with self._lock:
            bucket = self._buckets.setdefault(user_id, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                raise ApiError(
                    429,
                    "RATE_LIMITED",
                    "Too many requests. Please wait before retrying.",
                    headers={"Retry-After": "60"},
                )
            bucket.append(now)
            return len(bucket)

    async def reset(self) -> None:
        async with self._lock:
            self._buckets.clear()


rate_limiter = UserRateLimiter()
