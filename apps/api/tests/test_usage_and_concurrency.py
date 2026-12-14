"""Concurrency-safe usage reservation and reconciliation tests."""
from __future__ import annotations

import asyncio

import pytest

from app.errors import ApiError
from app.usage import usage_manager


async def test_concurrent_reservations_respect_quota():
    await usage_manager.set_quota_for_test("user-quota", 1000)

    async def try_reserve(idx: int):
        try:
            await usage_manager.reserve(f"res-{idx}", "user-quota", 600)
            return "ok"
        except ApiError as exc:
            return exc.code

    results = await asyncio.gather(try_reserve(1), try_reserve(2))
    assert sorted(results) == ["QUOTA_EXCEEDED", "ok"]

    summary = await usage_manager.get_summary("user-quota", live_billing_enabled=False)
    assert summary["reserved_ms"] == 600
    assert summary["remaining_ms"] == 400


async def test_release_reconciles_reserved_quota_on_failure():
    await usage_manager.set_quota_for_test("user-rel", 2000)
    await usage_manager.reserve("res-fail", "user-rel", 800)
    await usage_manager.release("res-fail")

    summary = await usage_manager.get_summary("user-rel", live_billing_enabled=False)
    assert summary["reserved_ms"] == 0
    assert summary["used_ms"] == 0
    assert summary["remaining_ms"] == 2000


async def test_commit_is_idempotent():
    await usage_manager.reserve("res-1", "user-commit", 500)
    await usage_manager.commit("res-1", actual_ms=500)
    await usage_manager.commit("res-1", actual_ms=500)

    summary = await usage_manager.get_summary("user-commit", live_billing_enabled=False)
    assert summary["used_ms"] == 500
    assert summary["reserved_ms"] == 0
