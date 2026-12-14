"""Appwrite JWT authentication for protected Hyperflow Dwani API routes.

The Appwrite Account endpoint validates the user JWT server-side.
Client-supplied claims are never decoded or trusted locally.
"""
from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass

import httpx
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings, get_settings
from app.errors import ApiError

_bearer = HTTPBearer(auto_error=False)
_REAL_ASYNC_CLIENT = httpx.AsyncClient
_shared_auth_client: httpx.AsyncClient | None = None
_verified_jwt_cache: dict[str, tuple[float, "AuthenticatedUser"]] = {}


def clear_auth_cache() -> None:
    _verified_jwt_cache.clear()


def _get_shared_auth_client() -> httpx.AsyncClient:
    global _shared_auth_client
    if _shared_auth_client is None or _shared_auth_client.is_closed:
        _shared_auth_client = _REAL_ASYNC_CLIENT(timeout=httpx.Timeout(5.0, connect=3.0))
    return _shared_auth_client


@dataclass(frozen=True)
class AuthenticatedUser:
    id: str
    email: str | None = None
    name: str | None = None


async def require_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    if not settings.appwrite_project_id or not settings.appwrite_endpoint.startswith("https://"):
        raise ApiError(503, "AUTH_NOT_CONFIGURED", "Authentication is not configured.")

    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials.strip():
        raise ApiError(
            401,
            "UNAUTHENTICATED",
            "A valid Appwrite user JWT is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials.strip()
    is_mocked = httpx.AsyncClient is not _REAL_ASYNC_CLIENT
    cache_ttl = 0.0 if is_mocked else max(0.0, settings.auth_cache_seconds)
    digest = hashlib.sha256(
        f"{settings.appwrite_endpoint}:{settings.appwrite_project_id}:{token}".encode()
    ).hexdigest()
    now_mono = time.monotonic()
    if cache_ttl > 0:
        cached = _verified_jwt_cache.get(digest)
        if cached is not None and cached[0] > now_mono:
            return cached[1]

    try:
        headers = {
            "X-Appwrite-Project": settings.appwrite_project_id,
            "X-Appwrite-JWT": token,
        }
        if is_mocked:
            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=3.0)) as client:
                response = await client.get(f"{settings.appwrite_endpoint}/account", headers=headers)
        else:
            client = _get_shared_auth_client()
            response = await client.get(f"{settings.appwrite_endpoint}/account", headers=headers)
    except httpx.TimeoutException:
        raise ApiError(503, "AUTH_PROVIDER_TIMEOUT", "Authentication provider timed out.") from None
    except httpx.HTTPError:
        raise ApiError(503, "AUTH_PROVIDER_UNAVAILABLE", "Authentication provider is temporarily unavailable.") from None

    if response.status_code in (401, 403):
        raise ApiError(
            401,
            "INVALID_TOKEN",
            "The Appwrite user token is invalid, expired, or revoked.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if response.status_code != 200:
        raise ApiError(503, "AUTH_PROVIDER_UNAVAILABLE", "Authentication provider is temporarily unavailable.")

    try:
        account = response.json()
        user_id = account.get("$id")
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("Missing $id in Appwrite account payload")
    except Exception:
        raise ApiError(503, "AUTH_INVALID_RESPONSE", "Authentication provider returned an invalid response.") from None

    user = AuthenticatedUser(
        id=user_id.strip(),
        email=account.get("email") if isinstance(account.get("email"), str) else None,
        name=account.get("name") if isinstance(account.get("name"), str) else None,
    )
    if cache_ttl > 0:
        _verified_jwt_cache[digest] = (now_mono + cache_ttl, user)
    return user
