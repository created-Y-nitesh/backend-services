# ==========================================================================
# SECURITY — JWT, password hashing, token utilities
# ==========================================================================
from __future__ import annotations
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ── Password ──────────────────────────────────────────────────────────────
def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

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

def cookie_kwargs(secure: bool = True) -> dict:
    return {
        "httponly": True,
        "secure": secure,
        "samesite": "lax",
        "domain": None,
    }
