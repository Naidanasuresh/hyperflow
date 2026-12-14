"""User-isolated settings routes (Phase 1 isolated store)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth import AuthenticatedUser, require_user
from app.db import user_store
from app.schemas import UserSettingsPayload

router = APIRouter(prefix="/v1", tags=["settings"])


@router.get("/settings", response_model=UserSettingsPayload)
async def get_settings_route(
    user: AuthenticatedUser = Depends(require_user),
) -> UserSettingsPayload:
    return await user_store.get_settings(user.id)


@router.put("/settings", response_model=UserSettingsPayload)
async def update_settings_route(
    payload: UserSettingsPayload,
    user: AuthenticatedUser = Depends(require_user),
) -> UserSettingsPayload:
    return await user_store.update_settings(user.id, payload)
