# ==========================================================================
# SECURITY — JWT, password hashing, token utilities
# ==========================================================================
from __future__ import annotations
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
from jose import JWTError, jwt

from app.core.config import settings

# ── Password ──────────────────────────────────────────────────────────────
# bcrypt is used directly rather than through passlib: passlib 1.7.4 reads
# `bcrypt.__about__.__version__`, which bcrypt >= 4.1 no longer defines, and
# on bcrypt 5.x that broken backend detection makes every hash() call raise
# ValueError. The stored hash format ($2b$...) is identical either way, so
# hashes written by the passlib version still verify here.
_BCRYPT_MAX_BYTES = 72


def _prepare(plain: str) -> bytes:
    """bcrypt only consumes the first 72 bytes and 5.x now rejects anything
    longer instead of silently truncating, so truncate explicitly."""
    return plain.encode("utf-8")[:_BCRYPT_MAX_BYTES]


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(_prepare(plain), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    if not plain or not hashed:
        return False
    try:
        return bcrypt.checkpw(_prepare(plain), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        # Malformed/legacy hash in the database — treat as a failed login
        # rather than a 500.
        return False

# ── JWT ───────────────────────────────────────────────────────────────────
def _now() -> datetime:
    return datetime.now(tz=timezone.utc)

def create_access_token(data: dict[str, Any]) -> str:
    payload = {
        **data,
        "exp": _now() + timedelta(minutes=settings.JWT_ACCESS_EXPIRE_MINUTES),
        "iat": _now(),
        "type": "access",
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)

def create_refresh_token(data: dict[str, Any]) -> str:
    payload = {
        **data,
        "exp": _now() + timedelta(days=settings.JWT_REFRESH_EXPIRE_DAYS),
        "iat": _now(),
        "type": "refresh",
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)

def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])

def is_token_valid(token: str) -> bool:
    try:
        decode_token(token)
        return True
    except JWTError:
        return False

# ── Verification / reset tokens ───────────────────────────────────────────
def generate_secure_token(length: int = 48) -> str:
    return secrets.token_urlsafe(length)

def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

# ── Cookie helpers ────────────────────────────────────────────────────────
COOKIE_ACCESS  = "access_token"
COOKIE_REFRESH = "refresh_token"

def cookie_kwargs(secure: bool | None = None) -> dict:
    """Attributes shared by every auth cookie.

    The frontend (InfinityFree) and this API (Vercel) live on different
    registrable domains, so the auth cookie is cross-site: it is only sent
    at all with SameSite=None, and SameSite=None is only accepted over
    HTTPS with Secure. `delete_cookie` must be given the same attributes
    or the browser keeps the original cookie on logout.
    """
    samesite = settings.COOKIE_SAMESITE.lower()
    is_secure = settings.COOKIE_SECURE if secure is None else secure
    if samesite == "none":
        # A SameSite=None cookie without Secure is rejected outright.
        is_secure = True
    return {
        "httponly": True,
        "secure": is_secure,
        "samesite": samesite,
        "path": "/",
    }
