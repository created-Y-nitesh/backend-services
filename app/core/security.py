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
    """
    Cross-site cookie config for Vercel backend ↔ InfinityFree frontends.
    
    Because the backend (backend-services-eosin.vercel.app) and frontends
    (tech-by-niteshh.xo.je, admin.tech-by-niteshh.xo.je) are on different
    domains, cookies MUST use SameSite=None + Secure=True for cross-site
    credentialed requests (credentials: "include") to work in browsers.
    
    SameSite=Lax only works for same-site requests. In production with
    cross-origin frontend/backend, we need None+Secure.
    """
    if secure:
        # Production: cross-site, requires SameSite=None + Secure
        return {
            "httponly": True,
            "secure": True,
            "samesite": "none",
            "domain": None,
        }
    else:
        # Local dev: same-site, Lax is fine
        return {
            "httponly": True,
            "secure": False,
            "samesite": "lax",
            "domain": None,
        }
