# ==========================================================================
# NOTIFICATION SERVICE — In-app + Telegram dispatch (no email)
# ==========================================================================
from __future__ import annotations
import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.notification import NotificationType

logger = logging.getLogger(__name__)


class NotificationService:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.col = db["notifications"]
        self.users_col = db["users"]

    async def create(self, user_id: str, ntype: NotificationType,
                     title: str, message: str, metadata: dict = {}) -> str:
        doc = {
            "user_id": user_id,
            "type": ntype.value,
            "title": title,
            "message": message,
            "read": False,
            "metadata": metadata,
            "created_at": datetime.now(tz=timezone.utc),
        }
        result = await self.col.insert_one(doc)
        return str(result.inserted_id)

    async def list_for_user(self, user_id: str, unread_only: bool = False) -> list[dict]:
        q: dict = {"user_id": user_id}
        if unread_only:
            q["read"] = False
        cursor = self.col.find(q).sort("created_at", -1).limit(50)
        return await cursor.to_list(50)

    async def mark_read(self, notif_id: str, user_id: str) -> bool:
        from bson import ObjectId
        r = await self.col.update_one(
            {"_id": ObjectId(notif_id), "user_id": user_id},
            {"$set": {"read": True}}
        )
        return r.modified_count > 0

    async def mark_all_read(self, user_id: str) -> int:
        r = await self.col.update_many(
            {"user_id": user_id, "read": False},
            {"$set": {"read": True}}
        )
        return r.modified_count

    # ── High-level helpers ────────────────────────────────────────────────
    async def send_welcome(self, user_id: str, name: str, email: str) -> None:
        await self.create(
            user_id, NotificationType.WELCOME,
            "Welcome to Nitesh Studio 🎉",
            f"Hi {name}! Your account is ready. Start by exploring services or submitting a project request.",
        )
        asyncio.create_task(self._notify_admin_new_signup(name, email))

    async def notify_new_request(
        self,
        client_name: str,
        client_email: str,
        client_telegram: str,
        service: str,
        project_title: str,
        budget: str,
        timeline: str,
        request_id: str,
    ) -> None:
        asyncio.create_task(self._telegram_new_request(
            client_name, client_email, client_telegram,
            service, project_title, budget, timeline, request_id
        ))

    async def notify_request_status(self, user_id: str, request_title: str, status: str) -> None:
        await self.create(
            user_id, NotificationType.PROJECT_REQUEST,
            f"Request Update: {request_title}",
            f"Your project request status changed to {status}.",
            {"status": status},
        )

    async def notify_project_status(self, user_id: str, project_title: str, status: str) -> None:
        await self.create(
            user_id, NotificationType.PROJECT_STATUS,
            f"Project Update: {project_title}",
            f"Your project is now in {status} phase.",
            {"status": status},
        )

    async def notify_payment(self, user_id: str, amount: float, currency: str, status: str) -> None:
        label = "received" if status == "SUCCESS" else "failed"
        await self.create(
            user_id, NotificationType.PAYMENT,
            f"Payment {label}",
            f"Payment of {currency} {amount:,.2f} was {label}.",
            {"amount": amount, "currency": currency, "status": status},
        )

    # ── Internal helpers ──────────────────────────────────────────────────
    async def _find_admin_id(self) -> Optional[str]:
        doc = await self.users_col.find_one({"role": "ADMIN"}, {"_id": 1})
        return str(doc["_id"]) if doc else None

    async def _notify_admin_new_signup(self, name: str, email: str) -> None:
        admin_id = await self._find_admin_id()
        if admin_id:
            await self.create(
                admin_id, NotificationType.SYSTEM,
                "New User Registered",
                f"{name} ({email}) just signed up.",
                {"name": name, "email": email},
            )

    async def _telegram_new_request(
        self,
        client_name: str,
        client_email: str,
        client_telegram: str,
        service: str,
        project_title: str,
        budget: str,
        timeline: str,
        request_id: str,
    ) -> None:
        try:
            from app.services.telegram import TelegramService
            await TelegramService().send_new_request_alert(
                client_name=client_name,
                client_email=client_email,
                client_telegram=client_telegram,
                service=service,
                project_title=project_title,
                budget=budget,
                timeline=timeline,
                request_id=request_id,
            )
        except Exception as e:
            logger.warning("Telegram new-request alert failed: %s", e)
