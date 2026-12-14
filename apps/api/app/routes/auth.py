"""Authentication session route."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth import AuthenticatedUser, require_user
from app.schemas import AuthSessionResponse

router = APIRouter(prefix="/v1/auth", tags=["auth"])


@router.get("/session", response_model=AuthSessionResponse)
async def get_session(user: AuthenticatedUser = Depends(require_user)) -> AuthSessionResponse:
    return AuthSessionResponse(user_id=user.id, email=user.email, name=user.name)
