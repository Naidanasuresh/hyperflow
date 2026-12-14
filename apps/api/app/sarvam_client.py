"""Sarvam AI-only provider interface (Phase 1 foundation).

Strict AI provider policy: Sarvam AI is the only permitted AI provider.
In Phase 1, live Sarvam calls are disabled/mocked so no live credits are consumed.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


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
    provider: str = "sarvam:saaras:v4"


class SarvamAdapter(Protocol):
    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language_code: str,
        mode: str = "transcribe",
    ) -> SarvamTranscriptionResult:
        ...


class UnconfiguredSarvamAdapter:
    """Default Phase 1 adapter until Phase 2 Sarvam integration is enabled."""

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language_code: str,
        mode: str = "transcribe",
    ) -> SarvamTranscriptionResult:
        raise SarvamProviderError(
            "SARVAM_PHASE1_DISABLED",
            "Live Sarvam inference is disabled in Phase 1 foundation.",
            status_code=503,
            retryable=False,
        )
