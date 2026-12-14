"""Shared Pydantic v2 schemas matching @hyperflow/shared-contracts."""
from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class LanguageCode(str, Enum):
    TE_IN = "te-IN"
    HI_IN = "hi-IN"
    TA_IN = "ta-IN"
    KN_IN = "kn-IN"
    ML_IN = "ml-IN"
    EN_IN = "en-IN"


class OutputScript(str, Enum):
    NATIVE = "native"
    ROMAN = "roman"


class TranslationMode(str, Enum):
    FORMAL = "formal"
    MODERN_COLLOQUIAL = "modern-colloquial"
    CLASSIC_COLLOQUIAL = "classic-colloquial"
    CODE_MIXED = "code-mixed"


class ProcessingStatus(str, Enum):
    QUEUED = "queued"
    RECORDING = "recording"
    UPLOADING = "uploading"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "hyperflow-dwani-api"
    version: str = "0.1.0"
    ai_provider: Literal["sarvam_ai_only"] = "sarvam_ai_only"


class ReadinessResponse(BaseModel):
    status: Literal["ready", "degraded"]
    appwrite_read_only_ok: bool
    sarvam_configured: bool
    live_billing_enabled: bool


class AuthSessionResponse(BaseModel):
    user_id: str
    email: str | None = None
    name: str | None = None
    provider: Literal["appwrite"] = "appwrite"


class LanguageInfo(BaseModel):
    code: LanguageCode
    name: str
    native_script: str
    roman_label: str


class LanguagesResponse(BaseModel):
    languages: list[LanguageInfo]
    output_scripts: list[OutputScript]


class UserSettingsPayload(BaseModel):
    default_source_language: LanguageCode = LanguageCode.TE_IN
    default_target_language: LanguageCode = LanguageCode.TE_IN
    default_output_script: OutputScript = OutputScript.NATIVE
    push_to_talk_shortcut: str = "Ctrl+Shift+Space"
    cloud_audio_consent: bool = False


class UsageSummaryResponse(BaseModel):
    user_id: str
    live_billing_enabled: bool
    plan_id: str
    monthly_quota_ms: int
    used_ms: int
    reserved_ms: int
    remaining_ms: int


class TranscriptionJobResponse(BaseModel):
    job_id: str
    request_id: str
    idempotency_key: str | None = None
    status: ProcessingStatus
    operation: str | None = None
    source_language: LanguageCode
    target_language: LanguageCode
    output_script: OutputScript
    pipeline_steps: list[str] = Field(default_factory=list)
    raw_transcript: str | None = None
    intermediate_text: str | None = None
    processed_text: str | None = None
    duration_ms: int = Field(ge=0)
    sarvam_latency_ms: int | None = None
    error_code: str | None = None
    error_message: str | None = None


class TranslationRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    source_language: LanguageCode
    target_language: LanguageCode
    output_script: OutputScript = OutputScript.NATIVE
    mode: TranslationMode = TranslationMode.MODERN_COLLOQUIAL


class TranslationResponse(BaseModel):
    request_id: str
    operation: str | None = None
    source_language: LanguageCode
    target_language: LanguageCode
    output_script: OutputScript
    translated_text: str
    provider: Literal["sarvam:mayura:v1"] = "sarvam:mayura:v1"
    sarvam_latency_ms: int | None = None


class TransliterationRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    source_language: LanguageCode
    target_language: LanguageCode
    target_script: OutputScript = OutputScript.ROMAN
    spoken_form: bool = False


class TransliterationResponse(BaseModel):
    request_id: str
    operation: str | None = None
    source_language: LanguageCode
    target_language: LanguageCode
    output_script: OutputScript = OutputScript.ROMAN
    transliterated_text: str
    provider: Literal["sarvam:transliterate"] = "sarvam:transliterate"
    sarvam_latency_ms: int | None = None
