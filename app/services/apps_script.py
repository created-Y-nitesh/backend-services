# ==========================================================================
# GOOGLE APPS SCRIPT SERVICE — FastAPI → Apps Script → Google Sheets
# No direct Google API. All Sheets ops go through Apps Script web app.
# ==========================================================================
from __future__ import annotations
import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def _enabled() -> bool:
    return bool(settings.GOOGLE_APPS_SCRIPT_URL and settings.GOOGLE_APPS_SCRIPT_SECRET)


async def _call(action: str, data: dict[str, Any], request_id: Optional[str] = None) -> bool:
    """Fire-and-forget call to Apps Script. Returns True on success."""
    if not _enabled():
        logger.debug("Apps Script not configured, skipping action: %s", action)
        return False
    payload = {
        "secret": settings.GOOGLE_APPS_SCRIPT_SECRET,
        "action": action,
        "request_id": request_id or str(uuid.uuid4()),
        "timestamp": datetime.now(tz=timezone.utc).isoformat(),
        "data": data,
    }
    try:
        # An Apps Script web app answers /exec with a 302 to
        # script.googleusercontent.com and only serves the real body there,
        # so redirects must be followed or every call fails on the redirect.
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            r = await client.post(settings.GOOGLE_APPS_SCRIPT_URL, json=payload)
            r.raise_for_status()
            # Apps Script's ContentService cannot set a real HTTP status code —
            # doPost() always replies 200 even for "Unauthorized"/"Unknown
            # action" failures. The *body* is the actual source of truth.
            body = r.json()
            if body.get("error"):
                logger.warning("Apps Script action '%s' rejected: %s", action, body.get("error"))
                return False
            return bool(body.get("ok"))
    except Exception as e:
        logger.warning("Apps Script call '%s' failed: %s", action, e)
        return False


class AppsScriptService:
    # ── Users ─────────────────────────────────────────────────────────────
    @staticmethod
    async def add_user(user_id: str, name: str, email: str,
                       telegram_username: str = "", phone: str = "",
                       company: str = "", country: str = "",
                       registered_at: str = "", status: str = "active") -> bool:
        data = {
            "user_id": user_id,
            "name": name,
            "email": email,
            "telegram_username": telegram_username,
            "phone": phone,
            "company": company,
            "country": country,
            "registered_at": registered_at,
            "status": status,
            "last_updated": datetime.now(tz=timezone.utc).isoformat(),
        }
        return await _call("add_user", data)

    @staticmethod
    async def update_user(user_id: str, **fields) -> bool:
        data = {"user_id": user_id, **fields,
                "last_updated": datetime.now(tz=timezone.utc).isoformat()}
        return await _call("update_user", data)

    @staticmethod
    async def disable_user(user_id: str) -> bool:
        return await _call("disable_user", {"user_id": user_id})

    # ── Certifications ────────────────────────────────────────────────────
    @staticmethod
    async def add_certificate(cert: dict) -> bool:
        return await _call("add_certificate", cert)

    @staticmethod
    async def update_certificate(cert_id: str, cert: dict) -> bool:
        data = {"cert_id": cert_id, **cert}
        return await _call("update_certificate", data)

    @staticmethod
    async def delete_certificate(cert_id: str) -> bool:
        return await _call("delete_certificate", {"cert_id": cert_id})

    # ── Contacts ──────────────────────────────────────────────────────────
    @staticmethod
    async def add_contact(contact: dict) -> bool:
        return await _call("add_contact", contact)
