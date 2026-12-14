"""Concurrency-safe usage reservation and idempotency manager.

In Phase 1, live billing and production Appwrite mutations are disabled.
All reservations, commits, and failure reconciliations are atomic under an
async lock and keyed by (user_id, idempotency_key) to prevent double charging.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from app.errors import ApiError

DEFAULT_MONTHLY_QUOTA_MS = 30 * 60 * 1000  # 30 minutes


@dataclass
class UsageReservation:
    reservation_id: str
    user_id: str
    reserved_ms: int
    status: str = "reserved"  # reserved | committed | released


@dataclass
class _UserQuotaState:
    monthly_quota_ms: int = DEFAULT_MONTHLY_QUOTA_MS
    used_ms: int = 0
    reserved_ms: int = 0


class UsageManager:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._users: dict[str, _UserQuotaState] = {}
        self._reservations: dict[str, UsageReservation] = {}
        self._idempotency_cache: dict[tuple[str, str], dict[str, Any]] = {}

    async def get_summary(self, user_id: str, live_billing_enabled: bool) -> dict[str, Any]:
        async with self._lock:
            state = self._users.get(user_id, _UserQuotaState())
            remaining = max(0, state.monthly_quota_ms - state.used_ms - state.reserved_ms)
            return {
                "user_id": user_id,
                "live_billing_enabled": live_billing_enabled,
                "plan_id": "free",
                "monthly_quota_ms": state.monthly_quota_ms,
                "used_ms": state.used_ms,
                "reserved_ms": state.reserved_ms,
                "remaining_ms": remaining,
            }

    async def get_idempotent_result(
        self, user_id: str, idempotency_key: str | None
    ) -> dict[str, Any] | None:
        if not idempotency_key:
            return None
        async with self._lock:
            cached = self._idempotency_cache.get((user_id, idempotency_key))
            return dict(cached) if cached is not None else None

    async def store_idempotent_result(
        self, user_id: str, idempotency_key: str | None, result: dict[str, Any]
    ) -> None:
        if not idempotency_key:
            return
        async with self._lock:
            self._idempotency_cache[(user_id, idempotency_key)] = dict(result)

    async def reserve(
        self, reservation_id: str, user_id: str, duration_ms: int
    ) -> UsageReservation:
        if duration_ms <= 0:
            raise ApiError(400, "INVALID_DURATION", "Audio duration must be positive.")
        async with self._lock:
            state = self._users.setdefault(user_id, _UserQuotaState())
            available = state.monthly_quota_ms - state.used_ms - state.reserved_ms
            if duration_ms > available:
                raise ApiError(
                    402,
                    "QUOTA_EXCEEDED",
                    "Monthly audio quota exceeded.",
                    details={"availableMs": available, "requestedMs": duration_ms},
                )
            state.reserved_ms += duration_ms
            res = UsageReservation(
                reservation_id=reservation_id,
                user_id=user_id,
                reserved_ms=duration_ms,
            )
            self._reservations[reservation_id] = res
            return res

    async def commit(self, reservation_id: str, actual_ms: int | None = None) -> None:
        async with self._lock:
            res = self._reservations.get(reservation_id)
            if res is None or res.status != "reserved":
                return
            state = self._users.setdefault(res.user_id, _UserQuotaState())
            state.reserved_ms = max(0, state.reserved_ms - res.reserved_ms)
            charged = res.reserved_ms if actual_ms is None else max(0, actual_ms)
            state.used_ms += charged
            res.status = "committed"

    async def release(self, reservation_id: str) -> None:
        """Reconcile and release reserved quota on failure or cancellation."""
        async with self._lock:
            res = self._reservations.get(reservation_id)
            if res is None or res.status != "reserved":
                return
            state = self._users.setdefault(res.user_id, _UserQuotaState())
            state.reserved_ms = max(0, state.reserved_ms - res.reserved_ms)
            res.status = "released"

    async def set_quota_for_test(self, user_id: str, monthly_quota_ms: int) -> None:
        async with self._lock:
            state = self._users.setdefault(user_id, _UserQuotaState())
            state.monthly_quota_ms = monthly_quota_ms

    async def reset(self) -> None:
        async with self._lock:
            self._users.clear()
            self._reservations.clear()
            self._idempotency_cache.clear()


usage_manager = UsageManager()
