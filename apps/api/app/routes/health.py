"""Health and readiness endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.db import appwrite_readonly
from app.schemas import HealthResponse, ReadinessResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse()


@router.get("/ready", response_model=ReadinessResponse)
async def ready(settings: Settings = Depends(get_settings)) -> ReadinessResponse:
    appwrite_ok = await appwrite_readonly.ping(settings)
    sarvam_ok = bool(settings.sarvam_api_key and not settings.sarvam_api_key.startswith("replace-with"))
    status = "ready" if appwrite_ok else "degraded"
    return ReadinessResponse(
        status=status,
        appwrite_read_only_ok=appwrite_ok,
        sarvam_configured=sarvam_ok,
        live_billing_enabled=settings.live_billing_enabled,
    )
