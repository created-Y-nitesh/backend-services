# ==========================================================================
# AUTH SERVICE — no email dependencies
# ==========================================================================
from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import (
    hash_password, verify_password, create_access_token,
    create_refresh_token, decode_token, generate_secure_token, hash_token,
)
from app.core.exceptions import (
    UnauthorizedError, ConflictError, NotFoundError, ValidationError
)
from app.core.config import settings
from app.models.user import UserRole
from app.repositories.users import UserRepository
from app.services.notification import NotificationService

logger = logging.getLogger(__name__)


class AuthService:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.repo = UserRepository(db)
        self.notif = NotificationService(db)
        self.refresh_col = db["refresh_tokens"]

    async def signup(self, name: str, email: str, password: str,
                     telegram_username: Optional[str] = None,
                     company: Optional[str] = None) -> dict:
        email = email.lower().strip()
        if await self.repo.email_exists(email):
            raise ConflictError("An account with this email already exists.")

        user_data = {
            "name": name.strip(),
            "email": email,
            "password_hash": hash_password(password),
            "role": UserRole.CLIENT.value,
            "telegram_username": telegram_username,
            "company": company,
            "is_active": True,
            "is_verified": True,  # No email verification — auto-verify
            "created_at": datetime.now(tz=timezone.utc),
            "updated_at": datetime.now(tz=timezone.utc),
        }
        user_id = await self.repo.create(user_data)
        logger.info("New user registered: %s (%s)", name, email)

        # Welcome in-app notification + admin alert
        try:
            await self.notif.send_welcome(user_id=user_id, name=name, email=email)
        except Exception as e:
            logger.warning("Welcome notification failed: %s", e)

        # Sync to Google Sheets via Apps Script. Best-effort now; on failure
        # a sync job is queued so it can be retried later. Either way,
        # MongoDB user creation above has already succeeded and is final.
        try:
            from app.services.sync_jobs import queue_sync
            await queue_sync(
                self.repo.col.database, "user", user_id, "add_user",
                {
                    "user_id": user_id,
                    "name": name.strip(),
                    "email": email,
                    "telegram_username": telegram_username or "",
                    "company": company or "",
                    "registered_at": datetime.now(tz=timezone.utc).isoformat(),
                    "status": "active",
                },
            )
        except Exception as e:
            logger.warning("Apps Script user sync failed: %s", e)

        return {"user_id": user_id}

    async def login(self, email: str, password: str) -> dict:
        email = email.lower().strip()
        doc = await self.repo.find_by_email(email)
        if not doc or not verify_password(password, doc.get("password_hash", "")):
            raise UnauthorizedError("Invalid email or password.")
        if not doc.get("is_active"):
            raise UnauthorizedError("Your account has been deactivated.")

        user_id = str(doc["_id"])
        role = doc.get("role", "CLIENT")
        access_token = create_access_token({"sub": user_id, "role": role})
        refresh_token = create_refresh_token({"sub": user_id})

        from datetime import timedelta
        now = datetime.now(tz=timezone.utc)
        await self.refresh_col.insert_one({
            "user_id": user_id,
            "token_hash": hash_token(refresh_token),
            "created_at": now,
            # Must match the JWT's own lifetime — the refresh_tokens TTL
            # index expires the row on this field. (The previous
            # `.replace(year=year + 1)` also raised ValueError on Feb 29.)
            "expires_at": now + timedelta(days=settings.JWT_REFRESH_EXPIRE_DAYS),
        })

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user_id": user_id,
            "role": role,
        }

    async def refresh(self, refresh_token: str) -> dict:
        try:
            payload = decode_token(refresh_token)
        except Exception:
            raise UnauthorizedError("Invalid or expired refresh token.")

        if payload.get("type") != "refresh":
            raise UnauthorizedError("Invalid token type.")

        token_hash = hash_token(refresh_token)
        stored = await self.refresh_col.find_one({"token_hash": token_hash})
        if not stored:
            raise UnauthorizedError("Refresh token revoked.")

        user_id = payload["sub"]
        doc = await self.repo.find_by_id(user_id)
        if not doc or not doc.get("is_active"):
            raise UnauthorizedError("User not found or inactive.")

        role = doc.get("role", "CLIENT")
        new_access = create_access_token({"sub": user_id, "role": role})
        return {"access_token": new_access, "user_id": user_id, "role": role}

    async def logout(self, refresh_token: str) -> None:
        token_hash = hash_token(refresh_token)
        await self.refresh_col.delete_one({"token_hash": token_hash})

    async def forgot_password(self, email: str) -> Optional[str]:
        email = email.lower().strip()
        doc = await self.repo.find_by_email(email)
        if not doc:
            return None
        from datetime import timedelta
        token = generate_secure_token()
        await self.repo.update(str(doc["_id"]), {
            "reset_token_hash": hash_token(token),
            "reset_token_expires": datetime.now(tz=timezone.utc) + timedelta(hours=1),
        })
        return token

    async def reset_password(self, token: str, new_password: str) -> bool:
        token_hash = hash_token(token)
        doc = await self.repo.find_by_reset_token(token_hash)
        if not doc:
            raise ValidationError("Invalid or expired reset token.")
        await self.repo.update(str(doc["_id"]), {
            "password_hash": hash_password(new_password),
            "reset_token_hash": None,
            "reset_token_expires": None,
        })
        return True

    async def get_current_user(self, user_id: str) -> dict:
        doc = await self.repo.find_by_id(user_id)
        if not doc:
            raise NotFoundError("User")
        doc["_id"] = str(doc["_id"])
        doc.pop("password_hash", None)
        doc.pop("verification_token_hash", None)
        doc.pop("reset_token_hash", None)
        doc.pop("reset_token_expires", None)
        # fullName/telegramUsername mirror the frontend's camelCase field
        # expectations (app.js, dashboard.js, profile.js) without forcing
        # every other backend response to switch naming conventions.
        doc["fullName"] = doc.get("name")
        doc["telegramUsername"] = doc.get("telegram_username")
        return doc

    async def update_profile(self, user_id: str, updates: dict) -> dict:
        clean = {k: v for k, v in updates.items() if v is not None}
        if not clean:
            return await self.get_current_user(user_id)
        await self.repo.update(user_id, clean)
        doc = await self.get_current_user(user_id)

        # Mirror the updated contact fields to Google Sheets via Apps
        # Script. MongoDB is already updated and authoritative regardless
        # of whether this sync succeeds.
        try:
            from app.services.sync_jobs import queue_sync
            await queue_sync(self.repo.col.database, "user", user_id, "update_user", {
                "user_id": user_id,
                "name": doc.get("name"),
                "email": doc.get("email"),
                "telegram_username": doc.get("telegram_username") or "",
                "company": doc.get("company") or "",
                "country": doc.get("country") or "",
                "phone": doc.get("phone") or "",
            })
        except Exception as e:
            logger.warning("Apps Script user update sync failed: %s", e)

        return doc

    async def change_password(self, user_id: str, current_password: str, new_password: str) -> None:
        doc = await self.repo.find_by_id(user_id)
        if not doc or not verify_password(current_password, doc.get("password_hash", "")):
            raise UnauthorizedError("Current password is incorrect.")
        await self.repo.update(user_id, {"password_hash": hash_password(new_password)})
