"""Same-language script transliteration route using Sarvam Transliterate."""
from __future__ import annotations

import asyncio
import uuid

from fastapi import APIRouter, Depends, Request

from app.auth import AuthenticatedUser, require_user
from app.config import Settings, get_settings
from app.errors import ApiError
from app.rate_limit import rate_limiter
from app.sarvam_client import SarvamAdapter, SarvamHttpClient, SarvamProviderError
from app.schemas import TransliterationRequest, TransliterationResponse

router = APIRouter(prefix="/v1/transliterations", tags=["transliterations"])


def get_sarvam_client(settings: Settings = Depends(get_settings)) -> SarvamAdapter:
    return SarvamHttpClient(
        api_key=settings.sarvam_api_key,
        timeout_seconds=settings.sarvam_timeout_seconds,
        live_enabled=settings.sarvam_live_enabled,
    )


@router.post("", response_model=TransliterationResponse)
async def transliterate_text(
    request: Request,
    payload: TransliterationRequest,
    user: AuthenticatedUser = Depends(require_user),
    settings: Settings = Depends(get_settings),
    sarvam: SarvamAdapter = Depends(get_sarvam_client),
) -> TransliterationResponse:
    await rate_limiter.check_and_consume(user.id, settings.user_rpm_limit)
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))

    if payload.source_language == payload.target_language:
        return TransliterationResponse(
            request_id=request_id,
            source_language=payload.source_language,
            target_language=payload.target_language,
            transliterated_text=payload.text,
            sarvam_latency_ms=0,
        )

    try:
        result = await asyncio.wait_for(
            sarvam.transliterate(
                payload.text,
                source_language_code=payload.source_language.value,
                target_language_code=payload.target_language.value,
                spoken_form=payload.spoken_form,
            ),
            timeout=settings.sarvam_timeout_seconds,
        )
    except asyncio.TimeoutError:
        raise ApiError(504, "SARVAM_TIMEOUT", "Sarvam transliteration timed out.") from None
    except SarvamProviderError as exc:
        raise ApiError(exc.status_code, exc.code, exc.message) from None

    return TransliterationResponse(
        request_id=request_id,
        source_language=payload.source_language,
        target_language=payload.target_language,
        transliterated_text=result.transliterated_text,
        sarvam_latency_ms=result.sarvam_api_latency_ms,
    )
