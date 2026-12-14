"""Environment configuration for Hyperflow Dwani API."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    app_env: str
    api_host: str
    api_port: int
    log_level: str
    cors_allow_origins: tuple[str, ...]
    appwrite_endpoint: str
    appwrite_project_id: str
    appwrite_database_id: str
    appwrite_api_key: str
    sarvam_api_key: str
    sarvam_timeout_seconds: float
    sarvam_live_enabled: bool
    max_audio_bytes: int
    max_audio_duration_ms: int
    user_rpm_limit: int
    allow_debug_recording_retention: bool
    live_billing_enabled: bool
    auth_cache_seconds: float

    @property
    def is_release(self) -> bool:
        return self.app_env.lower() in {"production", "release", "staging"}

    @property
    def effective_recording_retention(self) -> bool:
        # Release builds must never retain temporary audio recordings.
        if self.is_release:
            return False
        return self.allow_debug_recording_retention


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    origins_raw = os.getenv(
        "CORS_ALLOW_ORIGINS",
        "http://127.0.0.1:1420,http://localhost:1420",
    )
    origins = tuple(o.strip() for o in origins_raw.split(",") if o.strip())
    return Settings(
        app_env=os.getenv("APP_ENV", "development").strip(),
        api_host=os.getenv("API_HOST", "127.0.0.1").strip(),
        api_port=int(os.getenv("API_PORT", "8787")),
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
        cors_allow_origins=origins,
        appwrite_endpoint=os.getenv(
            "APPWRITE_ENDPOINT", "https://sgp.cloud.appwrite.io/v1"
        ).strip().rstrip("/"),
        appwrite_project_id=os.getenv("APPWRITE_PROJECT_ID", "dwani").strip(),
        appwrite_database_id=os.getenv("APPWRITE_DATABASE_ID", "dwani-main").strip(),
        appwrite_api_key=os.getenv("APPWRITE_API_KEY", "").strip(),
        sarvam_api_key=os.getenv("SARVAM_API_KEY", "").strip(),
        sarvam_timeout_seconds=float(os.getenv("SARVAM_TIMEOUT_SECONDS", "20")),
        sarvam_live_enabled=_parse_bool(os.getenv("SARVAM_LIVE_ENABLED"), False),
        max_audio_bytes=int(os.getenv("MAX_AUDIO_BYTES", "10485760")),
        max_audio_duration_ms=int(os.getenv("MAX_AUDIO_DURATION_MS", "30000")),
        user_rpm_limit=int(os.getenv("USER_RPM_LIMIT", "20")),
        allow_debug_recording_retention=_parse_bool(
            os.getenv("ALLOW_DEBUG_RECORDING_RETENTION"), False
        ),
        live_billing_enabled=_parse_bool(os.getenv("LIVE_BILLING_ENABLED"), False),
        auth_cache_seconds=float(os.getenv("DWANI_AUTH_CACHE_SECONDS", "30")),
    )
