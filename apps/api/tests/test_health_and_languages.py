"""Health, readiness, and supported-language tests."""
from __future__ import annotations

from app.db import appwrite_readonly


def test_health_endpoint(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["ai_provider"] == "sarvam_ai_only"
    assert "X-Request-Id" in resp.headers


def test_ready_endpoint_degraded_without_real_appwrite_key(client, monkeypatch):
    async def fake_ping(_settings):
        return False

    monkeypatch.setattr(appwrite_readonly, "ping", fake_ping)
    resp = client.get("/ready")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "degraded"
    assert body["appwrite_read_only_ok"] is False
    assert body["live_billing_enabled"] is False


def test_languages_endpoint_returns_exact_six_languages(client):
    resp = client.get("/v1/languages")
    assert resp.status_code == 200
    codes = [item["code"] for item in resp.json()["languages"]]
    assert codes == ["te-IN", "hi-IN", "ta-IN", "kn-IN", "ml-IN", "en-IN"]
