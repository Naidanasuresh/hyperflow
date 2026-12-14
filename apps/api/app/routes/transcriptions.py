"""Transcription endpoint contract with idempotency, cancellation, retries, and cleanup."""
from __future__ import annotations

import asyncio
import tempfile
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Header, Request, UploadFile

from app.audio_cleanup import temp_audio_registry, validate_audio_upload
from app.auth import AuthenticatedUser, require_user
from app.config import Settings, get_settings
from app.errors import ApiError
from app.sarvam_client import (
    SarvamAdapter,
    SarvamProviderError,
    UnconfiguredSarvamAdapter,
)
from app.schemas import (
    LanguageCode,
    OutputScript,
    ProcessingStatus,
    TranscriptionJobResponse,
)
from app.usage import usage_manager

router = APIRouter(prefix="/v1/transcriptions", tags=["transcriptions"])

_cancelled_jobs: set[tuple[str, str]] = set()
_default_adapter = UnconfiguredSarvamAdapter()


def get_sarvam_adapter() -> SarvamAdapter:
    return _default_adapter


def mark_job_cancelled(user_id: str, job_id: str) -> None:
    _cancelled_jobs.add((user_id, job_id))


def is_job_cancelled(user_id: str, job_id: str) -> bool:
    return (user_id, job_id) in _cancelled_jobs


def reset_cancellation_state() -> None:
    _cancelled_jobs.clear()


@router.post("/{job_id}/cancel")
async def cancel_transcription(
    job_id: str,
    user: AuthenticatedUser = Depends(require_user),
) -> dict[str, str]:
    mark_job_cancelled(user.id, job_id)
    return {"job_id": job_id, "status": ProcessingStatus.CANCELLED.value}


@router.post("", response_model=TranscriptionJobResponse)
async def create_transcription(
    request: Request,
    file: UploadFile = File(...),
    source_language: LanguageCode = Form(LanguageCode.TE_IN),
    target_language: LanguageCode = Form(LanguageCode.TE_IN),
    output_script: OutputScript = Form(OutputScript.NATIVE),
    job_id: str | None = Form(None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user: AuthenticatedUser = Depends(require_user),
    settings: Settings = Depends(get_settings),
    sarvam: SarvamAdapter = Depends(get_sarvam_adapter),
) -> TranscriptionJobResponse:
    if idempotency_key:
        cached = await usage_manager.get_idempotent_result(user.id, idempotency_key)
        if cached is not None:
            return TranscriptionJobResponse(**cached)

    resolved_job_id = (job_id or str(uuid.uuid4())).strip()
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))

    audio_bytes = await file.read()
    wav_meta = validate_audio_upload(
        audio_bytes,
        file.content_type,
        max_bytes=settings.max_audio_bytes,
        max_duration_ms=settings.max_audio_duration_ms,
    )

    # Stage a temporary file to verify safe lifecycle cleanup on completion/failure/cancel.
    temp_dir = Path(tempfile.gettempdir()) / "hyperflow-dwani-audio"
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_path = temp_dir / f"rec-{resolved_job_id}.wav"
    temp_path.write_bytes(audio_bytes)
    temp_audio_registry.register_active(temp_path)

    reservation = await usage_manager.reserve(
        reservation_id=resolved_job_id,
        user_id=user.id,
        duration_ms=wav_meta.duration_ms,
    )

    try:
        if is_job_cancelled(user.id, resolved_job_id):
            await usage_manager.release(reservation.reservation_id)
            return TranscriptionJobResponse(
                job_id=resolved_job_id,
                request_id=request_id,
                idempotency_key=idempotency_key,
                status=ProcessingStatus.CANCELLED,
                source_language=source_language,
                target_language=target_language,
                output_script=output_script,
                duration_ms=wav_meta.duration_ms,
            )

        max_attempts = 3
        last_error: SarvamProviderError | None = None
        result = None

        for attempt in range(1, max_attempts + 1):
            if is_job_cancelled(user.id, resolved_job_id):
                await usage_manager.release(reservation.reservation_id)
                return TranscriptionJobResponse(
                    job_id=resolved_job_id,
                    request_id=request_id,
                    idempotency_key=idempotency_key,
                    status=ProcessingStatus.CANCELLED,
                    source_language=source_language,
                    target_language=target_language,
                    output_script=output_script,
                    duration_ms=wav_meta.duration_ms,
                )
            try:
                result = await asyncio.wait_for(
                    sarvam.transcribe(
                        audio_bytes,
                        language_code=source_language.value,
                        mode="transcribe",
                    ),
                    timeout=settings.sarvam_timeout_seconds,
                )
                break
            except asyncio.TimeoutError:
                last_error = SarvamProviderError(
                    "SARVAM_TIMEOUT",
                    "The speech provider timed out.",
                    status_code=504,
                    retryable=True,
                )
            except SarvamProviderError as exc:
                last_error = exc
                if not exc.retryable:
                    break
            if attempt < max_attempts:
                await asyncio.sleep(0.01)

        if is_job_cancelled(user.id, resolved_job_id):
            await usage_manager.release(reservation.reservation_id)
            return TranscriptionJobResponse(
                job_id=resolved_job_id,
                request_id=request_id,
                idempotency_key=idempotency_key,
                status=ProcessingStatus.CANCELLED,
                source_language=source_language,
                target_language=target_language,
                output_script=output_script,
                duration_ms=wav_meta.duration_ms,
            )

        if result is None:
            await usage_manager.release(reservation.reservation_id)
            assert last_error is not None
            raise ApiError(last_error.status_code, last_error.code, last_error.message)

        await usage_manager.commit(reservation.reservation_id, actual_ms=wav_meta.duration_ms)
        response = TranscriptionJobResponse(
            job_id=resolved_job_id,
            request_id=request_id,
            idempotency_key=idempotency_key,
            status=ProcessingStatus.COMPLETED,
            source_language=source_language,
            target_language=target_language,
            output_script=output_script,
            raw_transcript=result.transcript,
            processed_text=result.transcript,
            duration_ms=wav_meta.duration_ms,
        )
        await usage_manager.store_idempotent_result(
            user.id, idempotency_key, response.model_dump()
        )
        return response
    except Exception:
        await usage_manager.release(reservation.reservation_id)
        raise
    finally:
        temp_audio_registry.cleanup_file(
            temp_path,
            is_release=settings.is_release,
            retain_debug=settings.effective_recording_retention,
        )
