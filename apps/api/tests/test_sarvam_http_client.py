"""Mocked httpx tests for SarvamHttpClient (Saaras v4, Mayura v1, Transliterate)."""
from __future__ import annotations

import httpx
import pytest

from app.sarvam_client import SarvamHttpClient, SarvamProviderError


async def test_live_execution_disabled_by_default():
    client = SarvamHttpClient(api_key="test-key", live_enabled=False)
    with pytest.raises(SarvamProviderError) as exc:
        await client.transcribe(b"RIFF", language_code="te-IN")
    assert exc.value.code == "SARVAM_LIVE_DISABLED"
    assert exc.value.retryable is False


async def test_saaras_transcribe_success_with_telemetry():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/speech-to-text"
        assert request.headers["api-subscription-key"] == "mock-key"
        return httpx.Response(
            200,
            headers={"x-credits-balance": "42.50"},
            json={
                "transcript": "నమస్కారం",
                "language_code": "te-IN",
                "request_id": "sarvam-req-1",
            },
        )

    client = SarvamHttpClient(api_key="mock-key", transport=httpx.MockTransport(handler))
    result = await client.transcribe(b"RIFF", language_code="te-IN")
    assert result.transcript == "నమస్కారం"
    assert result.detected_language == "te-IN"
    assert result.credits_balance == "42.50"
    assert result.provider_request_id == "sarvam-req-1"
    assert result.sarvam_api_latency_ms is not None


async def test_mayura_translate_success():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/translate"
        return httpx.Response(200, json={"translated_text": "नमस्ते", "request_id": "tl-1"})

    client = SarvamHttpClient(api_key="mock-key", transport=httpx.MockTransport(handler))
    result = await client.translate(
        "నమస్కారం",
        source_language_code="te-IN",
        target_language_code="hi-IN",
        output_script="fully-native",
    )
    assert result.translated_text == "नमस्ते"


async def test_transliterate_success():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/transliterate"
        return httpx.Response(200, json={"transliterated_text": "namaskaram", "request_id": "tr-1"})

    client = SarvamHttpClient(api_key="mock-key", transport=httpx.MockTransport(handler))
    result = await client.transliterate(
        "నమస్కారం",
        source_language_code="te-IN",
        target_language_code="en-IN",
    )
    assert result.transliterated_text == "namaskaram"


@pytest.mark.parametrize(
    ("status_code", "expected_code", "expected_retryable"),
    [
        (401, "SARVAM_CREDENTIALS_REJECTED", False),
        (403, "SARVAM_CREDENTIALS_REJECTED", False),
        (402, "SARVAM_QUOTA_EXHAUSTED", False),
        (413, "SARVAM_PAYLOAD_TOO_LARGE", False),
        (429, "SARVAM_RATE_LIMITED", True),
        (500, "SARVAM_UNAVAILABLE", True),
        (503, "SARVAM_UNAVAILABLE", True),
        (400, "SARVAM_BAD_REQUEST", False),
    ],
)
async def test_sarvam_http_error_mapping(status_code, expected_code, expected_retryable):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json={"error": "simulated"})

    client = SarvamHttpClient(api_key="mock-key", transport=httpx.MockTransport(handler))
    with pytest.raises(SarvamProviderError) as exc:
        await client.transcribe(b"RIFF", language_code="te-IN")
    assert exc.value.code == expected_code
    assert exc.value.retryable is expected_retryable


async def test_malformed_json_and_empty_transcript_rejected():
    def bad_json(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not-json")

    client1 = SarvamHttpClient(api_key="mock-key", transport=httpx.MockTransport(bad_json))
    with pytest.raises(SarvamProviderError) as exc1:
        await client1.transcribe(b"RIFF", language_code="te-IN")
    assert exc1.value.code == "SARVAM_INVALID_RESPONSE"

    def empty_text(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"transcript": "   "})

    client2 = SarvamHttpClient(api_key="mock-key", transport=httpx.MockTransport(empty_text))
    with pytest.raises(SarvamProviderError) as exc2:
        await client2.transcribe(b"RIFF", language_code="te-IN")
    assert exc2.value.code == "SARVAM_EMPTY_RESPONSE"
