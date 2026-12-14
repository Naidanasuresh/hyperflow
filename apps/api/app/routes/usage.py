"""User-isolated usage summary route."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth import AuthenticatedUser, require_user
from app.config import Settings, get_settings
from app.schemas import UsageSummaryResponse
from app.usage import usage_manager

router = APIRouter(prefix="/v1", tags=["usage"])


@router.get("/usage", response_model=UsageSummaryResponse)
async def get_usage(
    user: AuthenticatedUser = Depends(require_user),
    settings: Settings = Depends(get_settings),
) -> UsageSummaryResponse:
    summary = await usage_manager.get_summary(user.id, settings.live_billing_enabled)
    return UsageSummaryResponse(**summary)
