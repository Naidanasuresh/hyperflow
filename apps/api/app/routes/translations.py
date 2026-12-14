"""Text translation route using LanguageRouter, ScriptValidator, and Sarvam Mayura v1."""
from __future__ import annotations

import asyncio
import uuid

from fastapi import APIRouter, Depends, Request

from app.auth import AuthenticatedUser, require_user
from app.config import Settings, get_settings
from app.errors import ApiError
from app.language_engine import (
    OperationType,
    language_router,
    normalize_text_safely,
    script_validator,
)
from app.rate_limit import rate_limiter
from app.sarvam_client import SarvamAdapter, SarvamHttpClient, SarvamProviderError
from app.schemas import TranslationRequest, TranslationResponse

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

    plan = language_router.route_translation(
        payload.source_language,
        payload.target_language,
        payload.output_script,
    )
    if plan.operation == OperationType.IDENTITY:
        return TranslationResponse(
            request_id=request_id,
            operation=plan.operation.value,
            source_language=payload.source_language,
            target_language=payload.target_language,
            output_script=payload.output_script,
            translated_text=normalize_text_safely(payload.text),
            sarvam_latency_ms=0,
        )

    try:
        result = await asyncio.wait_for(
            sarvam.translate(
                payload.text,
                source_language_code=payload.source_language.value,
                target_language_code=payload.target_language.value,
                mode=payload.mode.value,
                output_script=plan.mayura_output_script,
            ),
            timeout=settings.sarvam_timeout_seconds,
        )
    except asyncio.TimeoutError:
        raise ApiError(504, "SARVAM_TIMEOUT", "Sarvam translation timed out.") from None
    except SarvamProviderError as exc:
        raise ApiError(exc.status_code, exc.code, exc.message) from None

    translated = normalize_text_safely(result.translated_text)
    validation = script_validator.validate(
        translated,
        language=plan.target_language,
        output_script=plan.target_script,
    )
    if not validation.valid:
        raise ApiError(
            502,
            validation.error_code or "SCRIPT_VALIDATION_FAILED",
            validation.error_message or "Translated output failed script validation.",
        )

    return TranslationResponse(
        request_id=request_id,
        operation=plan.operation.value,
        source_language=payload.source_language,
        target_language=payload.target_language,
        output_script=payload.output_script,
        translated_text=translated,
        sarvam_latency_ms=result.sarvam_api_latency_ms,
    )
