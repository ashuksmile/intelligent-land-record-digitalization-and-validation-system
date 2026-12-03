from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.core.config import get_settings

UserRole = Literal["citizen", "clerk", "reviewer", "admin"]
_BEARER = HTTPBearer(auto_error=False)


class AuthUser(BaseModel):
    """Authenticated user identity and role."""

    user_id: str
    role: UserRole


def create_access_token(
    user_id: str,
    role: UserRole,
    expires_minutes: int = 240,
) -> str:
    """Mint a signed HS256 JWT for the given user and role."""
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": user_id,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> AuthUser:
    """Verify and decode a JWT into AuthUser."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        return AuthUser(user_id=str(payload["sub"]), role=payload["role"])
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_BEARER),
) -> AuthUser:
    """FastAPI dependency returning authenticated user or rejecting missing token."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials required.",
        )
    return decode_access_token(credentials.credentials)


def require_roles(*allowed_roles: UserRole) -> Callable[[AuthUser], AuthUser]:
    """FastAPI dependency enforcing role-based access control."""

    def _checker(user: AuthUser = Depends(get_current_user)) -> AuthUser:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not permitted for this operation.",
            )
        return user

    return _checker
