# ==========================================================================
# API DEPENDENCIES — Auth extraction, DB injection, role guards
# ==========================================================================
from __future__ import annotations
from typing import Annotated

from fastapi import Depends, Cookie, Header
from jose import JWTError

from app.core.database import get_db
from app.core.security import decode_token, COOKIE_ACCESS
from app.core.exceptions import UnauthorizedError, ForbiddenError
from app.models.user import UserRole
from motor.motor_asyncio import AsyncIOMotorDatabase


def get_database() -> AsyncIOMotorDatabase:
    return get_db()


DB = Annotated[AsyncIOMotorDatabase, Depends(get_database)]


async def get_current_user_id(
    access_token: str | None = Cookie(default=None, alias=COOKIE_ACCESS),
    authorization: str | None = Header(default=None),
) -> str:
    """Extract user_id from either HttpOnly cookie or Authorization header."""
    token = None
    if access_token:
        token = access_token
    elif authorization and authorization.startswith("Bearer "):
        token = authorization[7:]

    if not token:
        raise UnauthorizedError()

    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            raise UnauthorizedError("Invalid token type.")
        return payload["sub"]
    except JWTError:
        raise UnauthorizedError("Token expired or invalid.")


async def get_current_role(
    access_token: str | None = Cookie(default=None, alias=COOKIE_ACCESS),
    authorization: str | None = Header(default=None),
) -> tuple[str, str]:
    """Return (user_id, role) from token."""
    token = None
    if access_token:
        token = access_token
    elif authorization and authorization.startswith("Bearer "):
        token = authorization[7:]

    if not token:
        raise UnauthorizedError()

    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            raise UnauthorizedError()
        return payload["sub"], payload.get("role", "CLIENT")
    except JWTError:
        raise UnauthorizedError("Token expired or invalid.")


async def require_client(
    creds: tuple[str, str] = Depends(get_current_role),
) -> str:
    user_id, role = creds
    return user_id  # Both CLIENT and ADMIN can access client endpoints


async def require_admin(
    creds: tuple[str, str] = Depends(get_current_role),
) -> str:
    user_id, role = creds
    if role != UserRole.ADMIN.value:
        raise ForbiddenError("Admin access required.")
    return user_id


CurrentUser = Annotated[str, Depends(require_client)]
AdminUser   = Annotated[str, Depends(require_admin)]
