"""Authentication, JWT validation, and user isolation tests."""
from __future__ import annotations

import httpx

from app.auth import AuthenticatedUser, require_user


def test_protected_route_requires_bearer_token(client):
    resp = client.get("/v1/auth/session")
    assert resp.status_code == 401
    assert resp.json()["detail"]["code"] == "UNAUTHENTICATED"


def test_invalid_appwrite_jwt_is_rejected(client, monkeypatch):
    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, *_args, **_kwargs):
            return httpx.Response(401, json={"message": "Invalid token"})

    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)
    resp = client.get(
        "/v1/auth/session",
        headers={"Authorization": "Bearer invalid-jwt"},
    )
    assert resp.status_code == 401
    assert resp.json()["detail"]["code"] == "INVALID_TOKEN"


def test_valid_appwrite_jwt_returns_verified_user(client, monkeypatch):
    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, *_args, **_kwargs):
            return httpx.Response(
                200,
                json={"$id": "user-123", "email": "u@example.com", "name": "Test User"},
            )

    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)
    resp = client.get(
        "/v1/auth/session",
        headers={"Authorization": "Bearer valid-jwt"},
    )
    assert resp.status_code == 200
    assert resp.json()["user_id"] == "user-123"


def test_user_isolation_for_settings(app, client):
    current_user = {"id": "user-a"}

    async def _dynamic_user():
        return AuthenticatedUser(id=current_user["id"])

    app.dependency_overrides[require_user] = _dynamic_user

    put_resp = client.put(
        "/v1/settings",
        json={
            "default_source_language": "hi-IN",
            "default_target_language": "en-IN",
            "default_output_script": "roman",
            "push_to_talk_shortcut": "Ctrl+Alt+D",
            "cloud_audio_consent": True,
        },
    )
    assert put_resp.status_code == 200

    current_user["id"] = "user-b"
    b_resp = client.get("/v1/settings")
    assert b_resp.status_code == 200
    assert b_resp.json()["default_source_language"] == "te-IN"
    assert b_resp.json()["cloud_audio_consent"] is False
