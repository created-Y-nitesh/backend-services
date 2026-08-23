# ==========================================================================
# WEBHOOK PROCESSOR — Razorpay webhook handler with Telegram notification
# ==========================================================================
from __future__ import annotations
import asyncio
import logging
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.payments.provider import get_payment_provider
from app.repositories.payments import PaymentRepository
from app.repositories.users import UserRepository
from app.services.notification import NotificationService
from app.services.telegram import TelegramService

logger = logging.getLogger(__name__)


class WebhookProcessor:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.provider = get_payment_provider()
        self.pay_repo = PaymentRepository(db)
        self.user_repo = UserRepository(db)
        self.notif = NotificationService(db)
        self.db = db

    def verify_signature(self, payload: bytes, signature: str) -> bool:
        return self.provider.verify_webhook_signature(payload, signature)

    async def process(self, event_type: str, data: dict) -> bool:
        try:
            if event_type in ("payment.captured", "payment.authorized"):
                return await self._handle_success(data)
            elif event_type == "payment.failed":
                return await self._handle_failure(data)
            elif event_type == "refund.created":
                return await self._handle_refund(data)
            else:
                logger.info("Unhandled webhook event: %s", event_type)
                return True
        except Exception as e:
            logger.error("Webhook processing error for %s: %s", event_type, e)
            return False

    async def _handle_success(self, data: dict) -> bool:
        order_id = data.get("order_id") or data.get("entity", {}).get("order_id")
        payment_id = data.get("id") or data.get("entity", {}).get("id")
        if not order_id:
            logger.warning("Webhook missing order_id in data: %s", data)
            return False

        doc = await self.pay_repo.find_by_order_ref(order_id)
        if not doc:
            logger.warning("Payment record not found for order: %s", order_id)
            return False

        # ── Idempotency: already processed ────────────────────────────────
        if doc.get("status") == "SUCCESS":
            logger.info("Duplicate webhook for order %s — skipping.", order_id)
            return True

        # ── Update payment to SUCCESS ──────────────────────────────────────
        payment_doc_id = str(doc["_id"])
        await self.pay_repo.update(payment_doc_id, {
            "status": "SUCCESS",
            "provider_reference": payment_id,
        })

        # ── Update project / milestone ─────────────────────────────────────
        await self._update_project_after_payment(payment_doc_id, doc)

        # ── In-app notification for client ─────────────────────────────────
        await self.notif.notify_payment(
            user_id=doc["client_id"],
            amount=doc["amount"],
            currency=doc["currency"],
            status="SUCCESS",
        )

        # ── Telegram admin alert (non-blocking) ────────────────────────────
        # Check duplicate Telegram notification guard
        if not doc.get("telegram_notified_at"):
            asyncio.create_task(
                self._send_telegram_payment_alert(doc, payment_id or "")
            )

        logger.info("Payment SUCCESS recorded for order %s", order_id)
        return True

    async def _send_telegram_payment_alert(self, payment_doc: dict, payment_id: str) -> None:
        """Non-blocking Telegram notification with duplicate guard."""
        payment_doc_id = str(payment_doc["_id"])
        try:
            # Fetch client info
            client = await self.user_repo.find_by_id(payment_doc["client_id"])
            client_name = client.get("name", "Unknown") if client else "Unknown"
            client_email = client.get("email", "") if client else ""
            client_telegram = client.get("telegram_username", "") if client else ""

            # Fetch project info
            project_id = payment_doc.get("project_id", "")
            project_title = "Unknown Project"
            service = "Unknown Service"
            if project_id:
                from bson import ObjectId
                try:
                    proj = await self.db["client_projects"].find_one({"_id": ObjectId(project_id)})
                    if proj:
                        project_title = proj.get("title", project_title)
                        service = proj.get("service_type", service)
                except Exception:
                    pass

            tg = TelegramService()
            sent = await tg.send_payment_alert(
                client_name=client_name,
                client_email=client_email,
                client_telegram=f"@{client_telegram}" if client_telegram else "",
                project_title=project_title,
                service=service,
                amount=payment_doc.get("amount", 0),
                currency=payment_doc.get("currency", "INR"),
                order_id=payment_doc.get("order_reference", ""),
                payment_id=payment_id,
                project_id=project_id,
            )

            if sent:
                # Mark Telegram notification sent to prevent duplicates
                await self.pay_repo.update(payment_doc_id, {
                    "telegram_notified_at": datetime.now(tz=timezone.utc).isoformat(),
                })
            else:
                logger.warning("Telegram payment alert failed for order %s",
                               payment_doc.get("order_reference"))
        except Exception as e:
            logger.error("Telegram payment alert error: %s", e)
            # Payment already SUCCESS — Telegram failure must NOT affect it

    async def _handle_failure(self, data: dict) -> bool:
        order_id = data.get("order_id") or data.get("entity", {}).get("order_id")
        if not order_id:
            return False
        doc = await self.pay_repo.find_by_order_ref(order_id)
        if doc:
            await self.pay_repo.update(str(doc["_id"]), {"status": "FAILED"})
            await self.notif.notify_payment(
                user_id=doc["client_id"], amount=doc["amount"],
                currency=doc["currency"], status="FAILED",
            )
        return True

    async def _handle_refund(self, data: dict) -> bool:
        payment_id = data.get("payment_id") or data.get("entity", {}).get("payment_id")
        if not payment_id:
            return False
        doc = await self.pay_repo.find_by_provider_ref(payment_id)
        if doc:
            await self.pay_repo.update(str(doc["_id"]), {"status": "REFUNDED"})
        return True

    async def _update_project_after_payment(self, payment_id: str, payment_doc: dict) -> None:
        project_id = payment_doc.get("project_id")
        if not project_id:
            return
        from bson import ObjectId
        try:
            await self.db["client_projects"].update_one(
                {"_id": ObjectId(project_id)},
                {"$set": {"updated_at": datetime.now(tz=timezone.utc)}},
            )
        except Exception as e:
            logger.warning("Project update after payment failed: %s", e)
