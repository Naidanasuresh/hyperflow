"""Text translation route using Sarvam Mayura v1."""
from __future__ import annotations

import asyncio
import uuid

from fastapi import APIRouter, Depends, Request

from app.auth import AuthenticatedUser, require_user
from app.config import Settings, get_settings
from app.errors import ApiError
from app.rate_limit import rate_limiter
from app.sarvam_client import SarvamAdapter, SarvamHttpClient, SarvamProviderError
from app.schemas import (
    OutputScript,
    TranslationRequest,
    TranslationResponse,
)

router = APIRouter(prefix="/v1/translations", tags=["translations"])


def get_sarvam_client(settings: Settings = Depends(get_settings)) -> SarvamAdapter:
    return SarvamHttpClient(
        api_key=settings.sarvam_api_key,
        timeout_seconds=settings.sarvam_timeout_seconds,
        live_enabled=settings.sarvam_live_enabled,
    )


@router.post("", response_model=TranslationResponse)
async def translate_text(
    request: Request,
    payload: TranslationRequest,
    user: AuthenticatedUser = Depends(require_user),
    settings: Settings = Depends(get_settings),
    sarvam: SarvamAdapter = Depends(get_sarvam_client),
) -> TranslationResponse:
    await rate_limiter.check_and_consume(user.id, settings.user_rpm_limit)
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))

    if payload.source_language == payload.target_language and payload.output_script == OutputScript.NATIVE:
        return TranslationResponse(
            request_id=request_id,
            source_language=payload.source_language,
            target_language=payload.target_language,
            output_script=payload.output_script,
            translated_text=payload.text,
            sarvam_latency_ms=0,
        )

    mayura_script: str | None = None
    if payload.target_language.value != "en-IN":
        mayura_script = "roman" if payload.output_script == OutputScript.ROMAN else "fully-native"

    try:
        result = await asyncio.wait_for(
            sarvam.translate(
                payload.text,
                source_language_code=payload.source_language.value,
                target_language_code=payload.target_language.value,
                mode=payload.mode.value,
                output_script=mayura_script,
            ),
            timeout=settings.sarvam_timeout_seconds,
        )
    except asyncio.TimeoutError:
        raise ApiError(504, "SARVAM_TIMEOUT", "Sarvam translation timed out.") from None
    except SarvamProviderError as exc:
        raise ApiError(exc.status_code, exc.code, exc.message) from None

    return TranslationResponse(
        request_id=request_id,
        source_language=payload.source_language,
        target_language=payload.target_language,
        output_script=payload.output_script,
        translated_text=result.translated_text,
        sarvam_latency_ms=result.sarvam_api_latency_ms,
    )
