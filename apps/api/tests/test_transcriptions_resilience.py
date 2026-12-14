"""Resilience tests: idempotency, cancellation, retries, timeouts, and audio cleanup."""
from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from app.audio_cleanup import TempAudioRegistry
from app.config import Settings
from app.routes.transcriptions import get_sarvam_adapter
from app.sarvam_client import SarvamProviderError, SarvamTranscriptionResult
from app.usage import usage_manager
from tests.conftest import make_pcm_wav, override_user


def test_duplicate_idempotency_key_does_not_double_charge(app, client):
    override_user(app, "user-idem")
    calls = 0

    class MockSarvam:
        async def transcribe(self, _audio, *, language_code: str, mode: str = "transcribe"):
            nonlocal calls
            calls += 1
            return SarvamTranscriptionResult(transcript="నమస్కారం", detected_language=language_code)

    app.dependency_overrides[get_sarvam_adapter] = lambda: MockSarvam()
    wav = make_pcm_wav(duration_ms=500)

    r1 = client.post(
        "/v1/transcriptions",
        headers={"Idempotency-Key": "idem-1"},
        files={"file": ("rec.wav", wav, "audio/wav")},
    )
    r2 = client.post(
        "/v1/transcriptions",
        headers={"Idempotency-Key": "idem-1"},
        files={"file": ("rec.wav", wav, "audio/wav")},
    )
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["job_id"] == r2.json()["job_id"]
    assert calls == 1

    usage = client.get("/v1/usage").json()
    assert usage["used_ms"] == 500


def test_retryable_error_retries_then_succeeds(app, client):
    override_user(app, "user-retry")
    attempts = 0

    class FlakySarvam:
        async def transcribe(self, _audio, *, language_code: str, mode: str = "transcribe"):
            nonlocal attempts
            attempts += 1
            if attempts < 2:
                raise SarvamProviderError("SARVAM_TEMP", "Transient error", 503, retryable=True)
            return SarvamTranscriptionResult(transcript="Hello", detected_language=language_code)

    app.dependency_overrides[get_sarvam_adapter] = lambda: FlakySarvam()
    resp = client.post(
        "/v1/transcriptions",
        files={"file": ("rec.wav", make_pcm_wav(400), "audio/wav")},
    )
    assert resp.status_code == 200
    assert attempts == 2


def test_non_retryable_error_does_not_retry_and_releases_quota(app, client):
    override_user(app, "user-noretry")
    attempts = 0

    class BadRequestSarvam:
        async def transcribe(self, _audio, *, language_code: str, mode: str = "transcribe"):
            nonlocal attempts
            attempts += 1
            raise SarvamProviderError("SARVAM_BAD_AUDIO", "Invalid audio", 400, retryable=False)

    app.dependency_overrides[get_sarvam_adapter] = lambda: BadRequestSarvam()
    resp = client.post(
        "/v1/transcriptions",
        files={"file": ("rec.wav", make_pcm_wav(400), "audio/wav")},
    )
    assert resp.status_code == 400
    assert attempts == 1
    assert client.get("/v1/usage").json()["reserved_ms"] == 0


def test_timeout_releases_quota_and_cleans_temp_file(app, client, monkeypatch):
    override_user(app, "user-timeout")

    class SlowSarvam:
        async def transcribe(self, _audio, *, language_code: str, mode: str = "transcribe"):
            await asyncio.sleep(0.2)
            return SarvamTranscriptionResult(transcript="Late", detected_language=language_code)

    from app.config import get_settings

    fast_timeout = Settings(
        app_env="development",
        api_host="127.0.0.1",
        api_port=8787,
        log_level="INFO",
        cors_allow_origins=("http://127.0.0.1:1420",),
        appwrite_endpoint="https://sgp.cloud.appwrite.io/v1",
        appwrite_project_id="dwani",
        appwrite_database_id="dwani-main",
        appwrite_api_key="",
        sarvam_api_key="",
        sarvam_timeout_seconds=0.02,
        max_audio_bytes=10485760,
        max_audio_duration_ms=30000,
        user_rpm_limit=20,
        allow_debug_recording_retention=False,
        live_billing_enabled=False,
        auth_cache_seconds=0.0,
    )
    app.dependency_overrides[get_settings] = lambda: fast_timeout
    app.dependency_overrides[get_sarvam_adapter] = lambda: SlowSarvam()

    resp = client.post(
        "/v1/transcriptions",
        data={"job_id": "job-timeout-1"},
        files={"file": ("rec.wav", make_pcm_wav(400), "audio/wav")},
    )
    assert resp.status_code == 504
    assert resp.json()["detail"]["code"] == "SARVAM_TIMEOUT"
    assert client.get("/v1/usage").json()["reserved_ms"] == 0

    temp_file = Path(tempfile.gettempdir()) / "hyperflow-dwani-audio" / "rec-job-timeout-1.wav"
    assert not temp_file.exists()


def test_cancelled_job_returns_cancelled_and_releases_quota(app, client):
    override_user(app, "user-cancel")

    class MockSarvam:
        async def transcribe(self, _audio, *, language_code: str, mode: str = "transcribe"):
            return SarvamTranscriptionResult(transcript="Should not emit", detected_language=language_code)

    app.dependency_overrides[get_sarvam_adapter] = lambda: MockSarvam()

    cancel_resp = client.post("/v1/transcriptions/job-cancel-1/cancel")
    assert cancel_resp.status_code == 200

    resp = client.post(
        "/v1/transcriptions",
        data={"job_id": "job-cancel-1"},
        files={"file": ("rec.wav", make_pcm_wav(400), "audio/wav")},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"
    assert resp.json()["processed_text"] is None
    assert client.get("/v1/usage").json()["used_ms"] == 0


def test_startup_cleanup_protects_active_recordings_and_release_disables_retention(tmp_path):
    registry = TempAudioRegistry()
    stale = tmp_path / "rec-stale.wav"
    active = tmp_path / "rec-active.wav"
    stale.write_bytes(b"RIFF")
    active.write_bytes(b"RIFF")
    registry.register_active(active)

    removed = registry.cleanup_stale_recordings(tmp_path)
    assert removed == 1
    assert not stale.exists()
    assert active.exists()

    # Even if retain_debug=True, release mode must delete the file.
    deleted = registry.cleanup_file(active, is_release=True, retain_debug=True)
    assert deleted is True
    assert not active.exists()
