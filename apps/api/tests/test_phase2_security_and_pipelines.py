"""Phase 2 security, pipeline routing, and transcript-preservation tests."""
from __future__ import annotations

import httpx
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app
from app.routes import transcriptions, translations, transliterations
from app.sarvam_client import SarvamHttpClient, SarvamProviderError, SarvamTranscriptionResult
from tests.conftest import make_pcm_wav, override_user


def test_transcription_requires_explicit_consent(app, client):
    override_user(app, "user-noconsent", grant_consent=False)
    resp = client.post(
        "/v1/transcriptions",
        files={"file": ("rec.wav", make_pcm_wav(400), "audio/wav")},
    )
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "CONSENT_REQUIRED"


def test_rate_limiting_returns_429(app, client):
    override_user(app, "user-rl")
    low_rpm = Settings(
        app_env="development",
        api_host="127.0.0.1",
        api_port=8787,
        log_level="INFO",
        cors_allow_origins=("http://127.0.0.1:1420",),
        appwrite_endpoint="https://sgp.cloud.appwrite.io/v1",
        appwrite_project_id="dwani",
        appwrite_database_id="dwani-main",
        appwrite_api_key="",
        sarvam_api_key="mock-key",
        sarvam_timeout_seconds=5.0,
        sarvam_live_enabled=False,
        max_audio_bytes=10485760,
        max_audio_duration_ms=30000,
        user_rpm_limit=2,
        allow_debug_recording_retention=False,
        live_billing_enabled=False,
        auth_cache_seconds=0.0,
    )
    app.dependency_overrides[get_settings] = lambda: low_rpm

    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"translated_text": "नमस्ते"})

    app.dependency_overrides[translations.get_sarvam_client] = lambda: SarvamHttpClient(
        api_key="mock-key", transport=httpx.MockTransport(handler)
    )

    body = {"text": "నమస్కారం", "source_language": "te-IN", "target_language": "hi-IN"}
    assert client.post("/v1/translations", json=body).status_code == 200
    assert client.post("/v1/translations", json=body).status_code == 200
    r3 = client.post("/v1/translations", json=body)
    assert r3.status_code == 429
    assert r3.json()["detail"]["code"] == "RATE_LIMITED"


def test_middleware_rejects_oversized_upload_before_buffering(monkeypatch):
    monkeypatch.setenv("MAX_AUDIO_BYTES", "100")
    get_settings.cache_clear()
    try:
        small_app = create_app()
        small_client = TestClient(small_app)
        resp = small_client.post(
            "/v1/transcriptions",
            headers={"Content-Length": "200000"},
            content=b"0" * 200000,
        )
        assert resp.status_code == 413
        assert resp.json()["detail"]["code"] == "PAYLOAD_TOO_LARGE"
    finally:
        get_settings.cache_clear()


def test_pipeline_selection_uses_shortest_valid_steps(app, client):
    override_user(app, "user-pipe")
    called_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        called_paths.append(request.url.path)
        if request.url.path == "/speech-to-text":
            return httpx.Response(200, json={"transcript": "నమస్కారం", "language_code": "te-IN"})
        if request.url.path == "/transliterate":
            return httpx.Response(200, json={"transliterated_text": "namaskaram"})
        if request.url.path == "/translate":
            return httpx.Response(200, json={"translated_text": "namaste"})
        return httpx.Response(404)

    app.dependency_overrides[transcriptions.get_sarvam_adapter] = lambda: SarvamHttpClient(
        api_key="mock-key", transport=httpx.MockTransport(handler)
    )
    wav = make_pcm_wav(400)

    # 1. Same language + native -> ASR only
    called_paths.clear()
    r1 = client.post(
        "/v1/transcriptions",
        data={"source_language": "te-IN", "target_language": "te-IN", "output_script": "native"},
        files={"file": ("rec.wav", wav, "audio/wav")},
    )
    assert r1.status_code == 200
    assert r1.json()["pipeline_steps"] == ["asr"]
    assert called_paths == ["/speech-to-text"]

    # 2. Same language + roman -> ASR + transliterate
    called_paths.clear()
    r2 = client.post(
        "/v1/transcriptions",
        data={"source_language": "te-IN", "target_language": "te-IN", "output_script": "roman"},
        files={"file": ("rec.wav", wav, "audio/wav")},
    )
    assert r2.status_code == 200
    assert r2.json()["pipeline_steps"] == ["asr", "transliterate"]
    assert r2.json()["processed_text"] == "namaskaram"
    assert called_paths == ["/speech-to-text", "/transliterate"]

    # 3. Different language + roman -> ASR + translate (with output_script=roman, 2 steps)
    called_paths.clear()
    r3 = client.post(
        "/v1/transcriptions",
        data={"source_language": "te-IN", "target_language": "hi-IN", "output_script": "roman"},
        files={"file": ("rec.wav", wav, "audio/wav")},
    )
    assert r3.status_code == 200
    assert r3.json()["pipeline_steps"] == ["asr", "translate"]
    assert r3.json()["raw_transcript"] == "నమస్కారం"
    assert r3.json()["processed_text"] == "namaste"
    assert called_paths == ["/speech-to-text", "/translate"]


def test_downstream_translation_failure_preserves_raw_asr_transcript(app, client):
    override_user(app, "user-preserve")

    class PartialFailureSarvam:
        async def transcribe(self, _audio, *, language_code: str, mode: str = "transcribe"):
            return SarvamTranscriptionResult(transcript="నమస్కారం", detected_language=language_code)

        async def translate(self, *_args, **_kwargs):
            raise SarvamProviderError("SARVAM_UNAVAILABLE", "Translation down", 503, retryable=True)

    app.dependency_overrides[transcriptions.get_sarvam_adapter] = lambda: PartialFailureSarvam()
    resp = client.post(
        "/v1/transcriptions",
        data={"source_language": "te-IN", "target_language": "hi-IN", "output_script": "native"},
        files={"file": ("rec.wav", make_pcm_wav(400), "audio/wav")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "failed"
    assert body["raw_transcript"] == "నమస్కారం"
    assert body["processed_text"] == "నమస్కారం"
    assert body["error_code"] == "SARVAM_UNAVAILABLE"


def test_translations_and_transliterations_routes(app, client):
    override_user(app, "user-text")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/translate":
            return httpx.Response(200, json={"translated_text": "வணக்கம்"})
        if request.url.path == "/transliterate":
            return httpx.Response(200, json={"transliterated_text": "vanakkam"})
        return httpx.Response(404)

    mock_client = SarvamHttpClient(api_key="mock-key", transport=httpx.MockTransport(handler))
    app.dependency_overrides[translations.get_sarvam_client] = lambda: mock_client
    app.dependency_overrides[transliterations.get_sarvam_client] = lambda: mock_client

    tl = client.post(
        "/v1/translations",
        json={"text": "నమస్కారం", "source_language": "te-IN", "target_language": "ta-IN"},
    )
    assert tl.status_code == 200
    assert tl.json()["translated_text"] == "வணக்கம்"

    tr = client.post(
        "/v1/transliterations",
        json={"text": "வணக்கம்", "source_language": "ta-IN", "target_language": "en-IN"},
    )
    assert tr.status_code == 200
    assert tr.json()["transliterated_text"] == "vanakkam"
