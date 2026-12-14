"""Pytest fixtures for Hyperflow Dwani API tests (all Sarvam & Appwrite calls mocked)."""
from __future__ import annotations

import io
import wave

import pytest
from fastapi.testclient import TestClient

from app.auth import AuthenticatedUser, clear_auth_cache, require_user
from app.db import user_store
from app.main import create_app
from app.rate_limit import rate_limiter
from app.routes.transcriptions import reset_cancellation_state
from app.schemas import UserSettingsPayload
from app.usage import usage_manager


def make_pcm_wav(duration_ms: int = 500, sample_rate: int = 16000) -> bytes:
    frames = int(sample_rate * (duration_ms / 1000.0))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(b"\x00\x00" * frames)
    return buf.getvalue()


@pytest.fixture(autouse=True)
async def reset_state():
    clear_auth_cache()
    await user_store.reset()
    await usage_manager.reset()
    await rate_limiter.reset()
    reset_cancellation_state()
    yield


@pytest.fixture()
def app():
    return create_app()


@pytest.fixture()
def client(app):
    return TestClient(app)


def override_user(
    app,
    user_id: str = "user-alpha",
    email: str = "alpha@example.com",
    *,
    grant_consent: bool = True,
):
    async def _fake_user():
        if grant_consent:
            await user_store.update_settings(
                user_id,
                UserSettingsPayload(cloud_audio_consent=True),
            )
        return AuthenticatedUser(id=user_id, email=email, name="Alpha User")

    app.dependency_overrides[require_user] = _fake_user
