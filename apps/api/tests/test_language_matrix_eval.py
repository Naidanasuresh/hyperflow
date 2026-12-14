"""Evaluation corpus integrity and mock Sarvam mode benchmark tests."""
from __future__ import annotations

import json
from pathlib import Path

import httpx

from app.config import Settings, get_settings
from app.language_engine import language_router, script_validator
from app.routes import transcriptions
from app.sarvam_client import SarvamHttpClient, SarvamTranscriptionResult
from app.schemas import LanguageCode, OutputScript
from tests.conftest import make_pcm_wav, override_user

CORPUS_PATH = Path(__file__).parent / "eval" / "corpus_v1.json"

_MOCK_NATIVE_BY_LANG = {
    "te-IN": "నేను రేపు Hyderabad లో 10 AM meeting కి వస్తాను.",
    "hi-IN": "मैं कल Hyderabad में 10 AM meeting में आऊँगा।",
    "ta-IN": "நான் நாளை Hyderabad 10 AM meeting க்கு வருவேன்.",
    "kn-IN": "ನಾನು ನಾಳೆ Hyderabad 10 AM meeting ಗೆ ಬರುತ್ತೇನೆ.",
    "ml-IN": "ഞാൻ നാളെ Hyderabad 10 AM meeting നു വരും.",
    "en-IN": "I will attend the 10 AM meeting in Hyderabad tomorrow.",
}

_MOCK_ROMAN_BY_LANG = {
    "te-IN": "Nenu repu Hyderabad lo 10 AM meeting ki vastanu.",
    "hi-IN": "Main kal Hyderabad mein 10 AM meeting mein aaunga.",
    "ta-IN": "Naan naalai Hyderabad 10 AM meeting kku varuven.",
    "kn-IN": "Naanu naale Hyderabad 10 AM meeting ge baruttene.",
    "ml-IN": "Njan naale Hyderabad 10 AM meeting nu varum.",
    "en-IN": "I will attend the 10 AM meeting in Hyderabad tomorrow.",
}


def test_evaluation_corpus_meets_100_plus_and_pending_review_policy():
    data = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    cases = data["cases"]
    assert len(cases) >= 100
    assert data["total_cases"] == len(cases)

    langs = {c["source_language"] for c in cases} | {c["target_language"] for c in cases}
    assert langs == {"te-IN", "hi-IN", "ta-IN", "kn-IN", "ml-IN", "en-IN"}

    ops = {c["operation"] for c in cases}
    assert ops == {"identity", "transliterate", "translate", "translate_and_transliterate"}

    for case in cases:
        assert case["review_status"] == "PENDING_HUMAN_REVIEW"
        assert case["expected_output"] == "PENDING_HUMAN_REVIEW"
        plan = language_router.route_speech(
            LanguageCode(case["source_language"]),
            LanguageCode(case["target_language"]),
            OutputScript(case["expected_script"]),
        )
        assert plan.operation.value == case["operation"]


def test_mock_benchmark_saaras_modes_and_6x6_matrix(app, client):
    override_user(app, "user-bench")
    bench_settings = Settings(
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
        user_rpm_limit=100,
        allow_debug_recording_retention=False,
        live_billing_enabled=False,
        auth_cache_seconds=0.0,
    )
    app.dependency_overrides[get_settings] = lambda: bench_settings
    wav = make_pcm_wav(400)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/speech-to-text":
            body_text = request.content.decode("latin1", errors="ignore")
            src = "te-IN"
            for code in ("te-IN", "hi-IN", "ta-IN", "kn-IN", "ml-IN", "en-IN"):
                if code in body_text:
                    src = code
                    break
            mode = "transcribe"
            for m in ("codemix", "translit", "transcribe"):
                if f'name="mode"\r\n\r\n{m}' in body_text:
                    mode = m
                    break
            transcript = _MOCK_ROMAN_BY_LANG[src] if mode == "translit" else _MOCK_NATIVE_BY_LANG[src]
            return httpx.Response(
                200,
                headers={"x-credits-balance": "100.00"},
                json={"transcript": transcript, "language_code": src},
            )
        if request.url.path == "/translate":
            payload = json.loads(request.content.decode("utf-8"))
            tgt = payload["target_language_code"]
            out_script = payload.get("output_script")
            text = _MOCK_ROMAN_BY_LANG[tgt] if out_script == "roman" else _MOCK_NATIVE_BY_LANG[tgt]
            return httpx.Response(200, json={"translated_text": text})
        if request.url.path == "/transliterate":
            payload = json.loads(request.content.decode("utf-8"))
            src = payload["source_language_code"]
            return httpx.Response(200, json={"transliterated_text": _MOCK_ROMAN_BY_LANG[src]})
        return httpx.Response(404)

    app.dependency_overrides[transcriptions.get_sarvam_adapter] = lambda: SarvamHttpClient(
        api_key="mock-key", transport=httpx.MockTransport(handler)
    )

    # Benchmark Saaras modes (transcribe, codemix, translit)
    for mode, out_script in (("transcribe", "native"), ("codemix", "native"), ("translit", "roman")):
        resp = client.post(
            "/v1/transcriptions",
            data={
                "source_language": "te-IN",
                "target_language": "te-IN",
                "output_script": out_script,
                "asr_mode": mode,
            },
            files={"file": ("rec.wav", wav, "audio/wav")},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "completed"
        assert "Hyderabad" in body["processed_text"]
        assert "10 AM" in body["processed_text"]

    # Verify all 36 native pairs in 6x6 matrix pass routing + script validation
    for src in ("te-IN", "hi-IN", "ta-IN", "kn-IN", "ml-IN", "en-IN"):
        for tgt in ("te-IN", "hi-IN", "ta-IN", "kn-IN", "ml-IN", "en-IN"):
            resp = client.post(
                "/v1/transcriptions",
                data={
                    "source_language": src,
                    "target_language": tgt,
                    "output_script": "native",
                },
                files={"file": ("rec.wav", wav, "audio/wav")},
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["status"] == "completed", f"Failed {src}->{tgt}: {body}"
            check = script_validator.validate(
                body["processed_text"],
                language=LanguageCode(tgt),
                output_script=OutputScript.NATIVE,
            )
            assert check.valid is True
            assert "Hyderabad" in body["processed_text"]
            assert "10 AM" in body["processed_text"]


def test_api_rejects_script_mismatch_and_preserves_raw_transcript(app, client):
    override_user(app, "user-mismatch")

    class MismatchedSarvam:
        async def transcribe(self, _audio, *, language_code: str, mode: str = "transcribe"):
            return SarvamTranscriptionResult(transcript="வணக்கம்", detected_language=language_code)

        async def transliterate(self, *_args, **_kwargs):
            from app.sarvam_client import SarvamTransliterationResult
            # Simulate wrong-script leak (Devanagari returned when Roman requested)
            return SarvamTransliterationResult(transliterated_text="नमस्ते")

    app.dependency_overrides[transcriptions.get_sarvam_adapter] = lambda: MismatchedSarvam()
    resp = client.post(
        "/v1/transcriptions",
        data={"source_language": "ta-IN", "target_language": "ta-IN", "output_script": "roman"},
        files={"file": ("rec.wav", make_pcm_wav(400), "audio/wav")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "failed"
    assert body["raw_transcript"] == "வணக்கம்"
    assert body["intermediate_text"] == "வணக்கம்"
    assert body["processed_text"] == "வணக்கம்"
    assert body["error_code"] == "SCRIPT_MISMATCH_UNEXPECTED_INDIC"
