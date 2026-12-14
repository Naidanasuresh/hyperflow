"""Read-only Appwrite connectivity & Phase 1 isolated user-scoped store.

Phase 1 policy:
- Never write to, delete, or migrate existing Dwani production tables.
- Appwrite access in Phase 1 is strictly read-only (`ping`).
- User-scoped settings and usage state are held in an isolated, lock-protected
  in-memory store until the namespaced `hf_*` schema proposal is approved.
"""
from __future__ import annotations

import asyncio
from urllib.parse import quote

import httpx

from app.config import Settings
from app.schemas import UserSettingsPayload


class ReadOnlyAppwriteClient:
    """Performs strictly read-only health/connectivity checks against Appwrite."""

    async def ping(self, settings: Settings) -> bool:
        if not settings.appwrite_api_key or settings.appwrite_api_key.startswith("replace-with"):
            return False
        url = f"{settings.appwrite_endpoint}/tablesdb/{quote(settings.appwrite_database_id, safe='')}"
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=3.0)) as client:
                resp = await client.get(
                    url,
                    headers={
                        "X-Appwrite-Project": settings.appwrite_project_id,
                        "X-Appwrite-Key": settings.appwrite_api_key,
                    },
                )
                return resp.status_code == 200
        except httpx.HTTPError:
            return False


class IsolatedUserStore:
    """User-isolated in-memory store for Phase 1 settings (no production DB writes)."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._settings_by_user: dict[str, UserSettingsPayload] = {}

    async def get_settings(self, user_id: str) -> UserSettingsPayload:
        async with self._lock:
            return self._settings_by_user.get(user_id, UserSettingsPayload()).model_copy()

    async def update_settings(self, user_id: str, payload: UserSettingsPayload) -> UserSettingsPayload:
        async with self._lock:
            stored = payload.model_copy()
            self._settings_by_user[user_id] = stored
            return stored.model_copy()

    async def reset(self) -> None:
        async with self._lock:
            self._settings_by_user.clear()


appwrite_readonly = ReadOnlyAppwriteClient()
user_store = IsolatedUserStore()
