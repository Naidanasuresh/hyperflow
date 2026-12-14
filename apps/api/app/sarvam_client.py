"""Sarvam AI-only HTTP adapters for Saaras v4, Mayura v1, and Transliterate.

Strict AI provider policy:
- Sarvam AI is the only permitted AI provider.
- API keys stay server-side only and are never logged or returned.
- Live execution is disabled by default (`SARVAM_LIVE_ENABLED=false`).
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

SARVAM_STT_ENDPOINT = "https://api.sarvam.ai/speech-to-text"
SARVAM_TRANSLATE_ENDPOINT = "https://api.sarvam.ai/translate"
SARVAM_TRANSLITERATE_ENDPOINT = "https://api.sarvam.ai/transliterate"

SAARAS_MODEL = "saaras:v4"
MAYURA_MODEL = "mayura:v1"


class SarvamProviderError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 503,
        *,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.retryable = retryable


@dataclass(frozen=True)
class SarvamTranscriptionResult:
    transcript: str
    detected_language: str
    provider: str = f"sarvam:{SAARAS_MODEL}"
    sarvam_api_latency_ms: int | None = None
    credits_balance: str | None = None
    provider_request_id: str | None = None


@dataclass(frozen=True)
class SarvamTranslationResult:
    translated_text: str
    provider: str = f"sarvam:{MAYURA_MODEL}"
    sarvam_api_latency_ms: int | None = None
    credits_balance: str | None = None
    provider_request_id: str | None = None


@dataclass(frozen=True)
class SarvamTransliterationResult:
    transliterated_text: str
    provider: str = "sarvam:transliterate"
    sarvam_api_latency_ms: int | None = None
    credits_balance: str | None = None
    provider_request_id: str | None = None


class SarvamAdapter(Protocol):
    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language_code: str,
        mode: str = "transcribe",
    ) -> SarvamTranscriptionResult:
        ...

    async def translate(
        self,
        text: str,
        *,
        source_language_code: str,
        target_language_code: str,
        mode: str = "modern-colloquial",
        output_script: str | None = None,
    ) -> SarvamTranslationResult:
        ...

    async def transliterate(
        self,
        text: str,
        *,
        source_language_code: str,
        target_language_code: str,
        spoken_form: bool = False,
    ) -> SarvamTransliterationResult:
        ...


class SarvamHttpClient:
    """Async Sarvam AI REST client with strict error mapping and telemetry."""

    def __init__(
        self,
        *,
        api_key: str,
        timeout_seconds: float = 20.0,
        live_enabled: bool = False,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key.strip()
        self._timeout = httpx.Timeout(timeout_seconds, connect=min(5.0, timeout_seconds))
        self._live_enabled = live_enabled
        self._transport = transport

    def _ensure_ready(self) -> str:
        # Mocked transports in tests bypass live-execution gate without hitting network.
        if self._transport is None and not self._live_enabled:
            raise SarvamProviderError(
                "SARVAM_LIVE_DISABLED",
                "Live Sarvam API execution is disabled.",
                status_code=503,
                retryable=False,
            )
        if not self._api_key or self._api_key.startswith("replace-with"):
            raise SarvamProviderError(
                "SARVAM_NOT_CONFIGURED",
                "The speech provider credentials are not configured.",
                status_code=503,
                retryable=False,
            )
        return self._api_key

    def _build_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=self._timeout, transport=self._transport)

    def _raise_for_status(self, response: httpx.Response, operation: str) -> None:
        status = response.status_code
        if status in (401, 403):
            raise SarvamProviderError(
                "SARVAM_CREDENTIALS_REJECTED",
                f"Sarvam credentials were rejected during {operation}.",
                status_code=503,
                retryable=False,
            )
        if status == 402:
            raise SarvamProviderError(
                "SARVAM_QUOTA_EXHAUSTED",
                "Sarvam provider credits are exhausted.",
                status_code=503,
                retryable=False,
            )
        if status == 413:
            raise SarvamProviderError(
                "SARVAM_PAYLOAD_TOO_LARGE",
                f"Sarvam rejected the {operation} payload as too large.",
                status_code=413,
                retryable=False,
            )
        if status == 429:
            raise SarvamProviderError(
                "SARVAM_RATE_LIMITED",
                "Sarvam rate limit reached. Please retry shortly.",
                status_code=503,
                retryable=True,
            )
        if status >= 500:
            raise SarvamProviderError(
                "SARVAM_UNAVAILABLE",
                f"Sarvam {operation} service is temporarily unavailable.",
                status_code=503,
                retryable=True,
            )
        if status >= 400:
            raise SarvamProviderError(
                "SARVAM_BAD_REQUEST",
                f"Sarvam rejected the {operation} request.",
                status_code=400,
                retryable=False,
            )

    def _parse_json(self, response: httpx.Response) -> dict[str, Any]:
        try:
            data = response.json()
        except ValueError:
            raise SarvamProviderError(
                "SARVAM_INVALID_RESPONSE",
                "Sarvam returned malformed JSON.",
                status_code=503,
                retryable=False,
            ) from None
        if not isinstance(data, dict):
            raise SarvamProviderError(
                "SARVAM_INVALID_RESPONSE",
                "Sarvam returned an unexpected response structure.",
                status_code=503,
                retryable=False,
            )
        return data

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language_code: str,
        mode: str = "transcribe",
    ) -> SarvamTranscriptionResult:
        api_key = self._ensure_ready()
        started = time.perf_counter()
        try:
            async with self._build_client() as client:
                response = await client.post(
                    SARVAM_STT_ENDPOINT,
                    headers={"api-subscription-key": api_key},
                    data={
                        "model": SAARAS_MODEL,
                        "language_code": language_code,
                        "mode": mode,
                    },
                    files={"file": ("recording.wav", audio_bytes, "audio/wav")},
                )
        except httpx.TimeoutException:
            raise SarvamProviderError(
                "SARVAM_TIMEOUT",
                "Sarvam speech recognition timed out.",
                status_code=504,
                retryable=True,
            ) from None
        except httpx.RequestError:
            raise SarvamProviderError(
                "SARVAM_UNAVAILABLE",
                "Sarvam speech recognition is temporarily unavailable.",
                status_code=503,
                retryable=True,
            ) from None

        latency_ms = int((time.perf_counter() - started) * 1000)
        self._raise_for_status(response, "speech-to-text")
        payload = self._parse_json(response)

        transcript = payload.get("transcript")
        if not isinstance(transcript, str) or not transcript.strip():
            raise SarvamProviderError(
                "SARVAM_EMPTY_RESPONSE",
                "Sarvam returned an empty transcript.",
                status_code=503,
                retryable=False,
            )

        detected = payload.get("language_code")
        return SarvamTranscriptionResult(
            transcript=transcript.strip(),
            detected_language=detected if isinstance(detected, str) and detected else language_code,
            sarvam_api_latency_ms=latency_ms,
            credits_balance=response.headers.get("x-credits-balance"),
            provider_request_id=payload.get("request_id")
            if isinstance(payload.get("request_id"), str)
            else None,
        )

    async def translate(
        self,
        text: str,
        *,
        source_language_code: str,
        target_language_code: str,
        mode: str = "modern-colloquial",
        output_script: str | None = None,
    ) -> SarvamTranslationResult:
        api_key = self._ensure_ready()
        body: dict[str, Any] = {
            "input": text,
            "source_language_code": source_language_code,
            "target_language_code": target_language_code,
            "model": MAYURA_MODEL,
            "mode": mode,
            "numerals_format": "international",
        }
        if output_script is not None:
            body["output_script"] = output_script

        started = time.perf_counter()
        try:
            async with self._build_client() as client:
                response = await client.post(
                    SARVAM_TRANSLATE_ENDPOINT,
                    headers={"api-subscription-key": api_key},
                    json=body,
                )
        except httpx.TimeoutException:
            raise SarvamProviderError(
                "SARVAM_TIMEOUT",
                "Sarvam translation timed out.",
                status_code=504,
                retryable=True,
            ) from None
        except httpx.RequestError:
            raise SarvamProviderError(
                "SARVAM_UNAVAILABLE",
                "Sarvam translation is temporarily unavailable.",
                status_code=503,
                retryable=True,
            ) from None

        latency_ms = int((time.perf_counter() - started) * 1000)
        self._raise_for_status(response, "translation")
        payload = self._parse_json(response)

        translated = payload.get("translated_text")
        if not isinstance(translated, str) or not translated.strip():
            raise SarvamProviderError(
                "SARVAM_EMPTY_RESPONSE",
                "Sarvam returned an empty translation.",
                status_code=503,
                retryable=False,
            )

        return SarvamTranslationResult(
            translated_text=translated.strip(),
            sarvam_api_latency_ms=latency_ms,
            credits_balance=response.headers.get("x-credits-balance"),
            provider_request_id=payload.get("request_id")
            if isinstance(payload.get("request_id"), str)
            else None,
        )

    async def transliterate(
        self,
        text: str,
        *,
        source_language_code: str,
        target_language_code: str,
        spoken_form: bool = False,
    ) -> SarvamTransliterationResult:
        api_key = self._ensure_ready()
        body: dict[str, Any] = {
            "input": text,
            "source_language_code": source_language_code,
            "target_language_code": target_language_code,
            "numerals_format": "international",
            "spoken_form": spoken_form,
        }

        started = time.perf_counter()
        try:
            async with self._build_client() as client:
                response = await client.post(
                    SARVAM_TRANSLITERATE_ENDPOINT,
                    headers={"api-subscription-key": api_key},
                    json=body,
                )
        except httpx.TimeoutException:
            raise SarvamProviderError(
                "SARVAM_TIMEOUT",
                "Sarvam transliteration timed out.",
                status_code=504,
                retryable=True,
            ) from None
        except httpx.RequestError:
            raise SarvamProviderError(
                "SARVAM_UNAVAILABLE",
                "Sarvam transliteration is temporarily unavailable.",
                status_code=503,
                retryable=True,
            ) from None

        latency_ms = int((time.perf_counter() - started) * 1000)
        self._raise_for_status(response, "transliteration")
        payload = self._parse_json(response)

        transliterated = payload.get("transliterated_text")
        if not isinstance(transliterated, str) or not transliterated.strip():
            raise SarvamProviderError(
                "SARVAM_EMPTY_RESPONSE",
                "Sarvam returned an empty transliteration.",
                status_code=503,
                retryable=False,
            )

        return SarvamTransliterationResult(
            transliterated_text=transliterated.strip(),
            sarvam_api_latency_ms=latency_ms,
            credits_balance=response.headers.get("x-credits-balance"),
            provider_request_id=payload.get("request_id")
            if isinstance(payload.get("request_id"), str)
            else None,
        )
