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

        # Sync to Google Sheets via Apps Script (non-blocking)
        try:
            import asyncio
            from app.services.apps_script import AppsScriptService
            asyncio.create_task(AppsScriptService.add_user(
                user_id=user_id,
                name=name.strip(),
                email=email,
                telegram_username=telegram_username or "",
                company=company or "",
                registered_at=datetime.now(tz=timezone.utc).isoformat(),
                status="active",
            ))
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

        await self.refresh_col.insert_one({
            "user_id": user_id,
            "token_hash": hash_token(refresh_token),
            "created_at": datetime.now(tz=timezone.utc),
            "expires_at": datetime.now(tz=timezone.utc).replace(
                year=datetime.now(tz=timezone.utc).year + 1
            ),
        })

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user_id": user_id,
            "role": role,
            "name": doc.get("name", ""),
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
        return doc
