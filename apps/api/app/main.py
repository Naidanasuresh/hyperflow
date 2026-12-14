"""FastAPI application entry point for Hyperflow Dwani."""
from __future__ import annotations

import json
import tempfile
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.audio_cleanup import temp_audio_registry
from app.config import get_settings
from app.routes import (
    auth,
    health,
    languages,
    settings as settings_routes,
    transcriptions,
    translations,
    transliterations,
    usage,
)

MULTIPART_OVERHEAD_BYTES = 65_536


class _BodyTooLarge(Exception):
    pass


class RequestBodyLimitMiddleware:
    """Reject oversized transcription uploads before FastAPI buffers multipart bodies."""

    def __init__(self, app, max_body_bytes: int) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope.get("method") != "POST"
            or scope.get("path") != "/v1/transcriptions"
        ):
            await self.app(scope, receive, send)
            return

        request_id = str(uuid.uuid4())
        headers = dict(scope.get("headers", []))
        try:
            declared = int(headers.get(b"content-length", b"0"))
        except (TypeError, ValueError):
            declared = 0

        async def send_413() -> None:
            body = json.dumps({
                "detail": {
                    "code": "PAYLOAD_TOO_LARGE",
                    "message": "The audio upload exceeds the maximum allowed request size.",
                    "requestId": request_id,
                }
            }).encode("utf-8")
            await send({
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                    (b"x-request-id", request_id.encode("ascii")),
                ],
            })
            await send({"type": "http.response.body", "body": body})

        if declared > self.max_body_bytes:
            await send_413()
            return

        received = 0
        response_started = False

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_body_bytes:
                    raise _BodyTooLarge()
            return message

        async def tracked_send(message):
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except _BodyTooLarge:
            if not response_started:
                await send_413()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    temp_dir = Path(tempfile.gettempdir()) / "hyperflow-dwani-audio"
    temp_audio_registry.cleanup_stale_recordings(temp_dir)
    yield


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title="Hyperflow Dwani API",
        version="0.1.0",
        docs_url="/docs" if not cfg.is_release else None,
        redoc_url=None,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_allow_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-Id"],
    )
    app.add_middleware(
        RequestBodyLimitMiddleware,
        max_body_bytes=cfg.max_audio_bytes + MULTIPART_OVERHEAD_BYTES,
    )

    @app.middleware("http")
    async def attach_request_id(request: Request, call_next):
        req_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
        request.state.request_id = req_id
        response = await call_next(request)
        response.headers["X-Request-Id"] = req_id
        return response

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(languages.router)
    app.include_router(settings_routes.router)
    app.include_router(usage.router)
    app.include_router(transcriptions.router)
    app.include_router(translations.router)
    app.include_router(transliterations.router)
    return app


app = create_app()
