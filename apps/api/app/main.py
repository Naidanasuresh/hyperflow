"""FastAPI application entry point for Hyperflow Dwani."""
from __future__ import annotations

import tempfile
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.audio_cleanup import temp_audio_registry
from app.config import get_settings
from app.routes import auth, health, languages, settings as settings_routes, transcriptions, usage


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
    return app


app = create_app()
