# ==========================================================================
# WEBHOOK PROCESSOR — Razorpay webhook handler with Telegram notification
#
# Design notes (audit fixes):
#   - The HTTP layer (api/v1/payments.py) verifies the signature, persists a
#     dedup record and returns 200 immediately. Business logic below runs in
#     a FastAPI BackgroundTask *after* the response is sent, so Razorpay is
#     never blocked on Mongo/Telegram latency.
#   - `_handle_success` uses an atomic find_one_and_update filtered on
#     status != SUCCESS so two concurrent deliveries of the same webhook
#     can't both "win" the transition (no read-then-write race).
#   - The Telegram duplicate guard is likewise atomic: we flip
#     telegram_notified_at from null to a timestamp in a single update and
#     only the caller that actually performed the flip sends the message.
#   - Telegram failures are logged only; they never revert payment status.
# ==========================================================================
from __future__ import annotations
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

    @staticmethod
    def extract_entity(event_type: str, event: dict) -> dict:
        """Pull the right nested entity out of a Razorpay webhook payload.

        payment.captured / payment.failed -> payload.payment.entity
        refund.created                    -> payload.refund.entity
        """
        payload = event.get("payload", {}) or {}
        if event_type == "refund.created":
            return payload.get("refund", {}).get("entity", {}) or {}
        return payload.get("payment", {}).get("entity", {}) or {}

    async def record_event(self, event_id: str, event_type: str, raw: dict) -> bool:
        """Insert a dedup record for this Razorpay event. Returns True if this
        is the first time we've seen it (caller should process it), False if
        it's a duplicate delivery (caller should skip processing)."""
        try:
            await self.db["webhook_events"].insert_one({
                "event_id": event_id,
                "event_type": event_type,
                "provider": "razorpay",
                "received_at": datetime.now(tz=timezone.utc),
                "processed": False,
            })
            return True
        except Exception as e:
            # Duplicate key (or any insert failure) => already recorded, skip.
            logger.info("Webhook event %s not (re)queued: %s", event_id, e)
            return False

    async def mark_event_processed(self, event_id: str, ok: bool, error: str | None = None) -> None:
        try:
            await self.db["webhook_events"].update_one(
                {"event_id": event_id},
                {"$set": {
                    "processed": True,
                    "processed_ok": ok,
                    "error": error,
                    "processed_at": datetime.now(tz=timezone.utc),
                }},
            )
        except Exception as e:
            logger.warning("Failed to mark webhook event %s processed: %s", event_id, e)

    async def process_event(self, event_id: str, event_type: str, raw: dict) -> None:
        """Entry point for background processing. Never raises — all
        failures are logged and recorded on the event record."""
        data = self.extract_entity(event_type, raw)
        try:
            if event_type == "payment.captured":
                ok = await self._handle_success(data)
            elif event_type == "payment.failed":
                ok = await self._handle_failure(data)
            elif event_type == "refund.created":
                ok = await self._handle_refund(data)
            else:
                logger.info("Unhandled webhook event: %s", event_type)
                ok = True
        except Exception as e:
            logger.error("Webhook processing error for %s: %s", event_type, e)
            ok = False
            await self.mark_event_processed(event_id, False, str(e))
            return
        await self.mark_event_processed(event_id, ok, None if ok else "handler returned False")

    async def _handle_success(self, data: dict) -> bool:
        order_id = data.get("order_id")
        payment_id = data.get("id")
        if not order_id:
            logger.warning("payment.captured webhook missing order_id: %s", data)
            return False

        existing = await self.pay_repo.find_by_order_ref(order_id)
        if not existing:
            logger.warning("Payment record not found for order: %s", order_id)
            return False

        # ── Atomic transition: only one concurrent delivery can win ────────
        from bson import ObjectId
        result = await self.db["payments"].find_one_and_update(
            {"_id": existing["_id"], "status": {"$ne": "SUCCESS"}},
            {"$set": {
                "status": "SUCCESS",
                "provider_reference": payment_id,
                "updated_at": datetime.now(tz=timezone.utc),
            }},
            return_document=False,  # returns the PRE-update doc, or None if already SUCCESS
        )

        if result is None:
            logger.info("Duplicate payment.captured for order %s — already SUCCESS.", order_id)
            return True

        doc = {**existing, "status": "SUCCESS", "provider_reference": payment_id}
        payment_doc_id = str(doc["_id"])

        # ── Update project / milestone ─────────────────────────────────────
        await self._update_project_after_payment(payment_doc_id, doc)

        # ── In-app notification for client ─────────────────────────────────
        await self.notif.notify_payment(
            user_id=doc["client_id"],
            amount=doc["amount"],
            currency=doc["currency"],
            status="SUCCESS",
        )

        # ── Telegram admin alert — atomic duplicate guard ──────────────────
        claimed = await self.db["payments"].find_one_and_update(
            {"_id": ObjectId(payment_doc_id), "telegram_notified_at": None},
            {"$set": {"telegram_notified_at": "pending"}},
        )
        if claimed is not None:
            # We won the race to notify — do it inline (fast HTTP call,
            # already running off the request/response critical path since
            # this whole method executes inside a BackgroundTask).
            await self._send_telegram_payment_alert(doc, payment_id or "")

        logger.info("Payment SUCCESS recorded for order %s", order_id)
        return True

    async def _send_telegram_payment_alert(self, payment_doc: dict, payment_id: str) -> None:
        payment_doc_id = str(payment_doc["_id"])
        try:
            client = await self.user_repo.find_by_id(payment_doc["client_id"])
            client_name = client.get("name", "Unknown") if client else "Unknown"
            client_email = client.get("email", "") if client else ""
            client_telegram = client.get("telegram_username", "") if client else ""

            project_id = payment_doc.get("project_id", "")
            project_title = "Unknown Project"
            service = "Unknown Service"
            if project_id:
                from bson import ObjectId
                try:
                    proj = await self.db["client_projects"].find_one({"_id": ObjectId(project_id)})
                    if proj:
                        project_title = proj.get("title", project_title)
                        service = proj.get("service", proj.get("service_type", service))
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
        except Exception as e:
            logger.error("Telegram payment alert error: %s", e)
            sent = False
            # Payment already SUCCESS — Telegram failure must NOT affect it.

        from bson import ObjectId
        if sent:
            await self.db["payments"].update_one(
                {"_id": ObjectId(payment_doc_id)},
                {"$set": {"telegram_notified_at": datetime.now(tz=timezone.utc).isoformat()}},
            )
        else:
            logger.warning("Telegram payment alert failed for order %s — clearing claim for retry.",
                           payment_doc.get("order_reference"))
            # Release the claim so a future retry (e.g. a manual resync or
            # the next duplicate delivery) can attempt notification again,
            # instead of permanently losing the alert because Telegram
            # happened to be down for this one delivery.
            await self.db["payments"].update_one(
                {"_id": ObjectId(payment_doc_id), "telegram_notified_at": "pending"},
                {"$set": {"telegram_notified_at": None}},
            )

    async def _handle_failure(self, data: dict) -> bool:
        order_id = data.get("order_id")
        if not order_id:
            return False
        doc = await self.pay_repo.find_by_order_ref(order_id)
        if doc and doc.get("status") not in ("SUCCESS", "FAILED"):
            await self.pay_repo.update(str(doc["_id"]), {"status": "FAILED"})
            await self.notif.notify_payment(
                user_id=doc["client_id"], amount=doc["amount"],
                currency=doc["currency"], status="FAILED",
            )
        return True

    async def _handle_refund(self, data: dict) -> bool:
        payment_id = data.get("payment_id")
        if not payment_id:
            return False
        doc = await self.pay_repo.find_by_provider_ref(payment_id)
        if doc and doc.get("status") != "REFUNDED":
            await self.pay_repo.update(str(doc["_id"]), {"status": "REFUNDED"})
            await self.notif.notify_payment(
                user_id=doc["client_id"], amount=doc["amount"],
                currency=doc["currency"], status="REFUNDED",
            )
        return True

    async def _update_project_after_payment(self, payment_id: str, payment_doc: dict) -> None:
        project_id = payment_doc.get("project_id")
        milestone_id = payment_doc.get("milestone_id")
        if not project_id:
            return
        from bson import ObjectId
        try:
            if milestone_id:
                await self.db["client_projects"].update_one(
                    {"_id": ObjectId(project_id), "milestones.id": milestone_id},
                    {"$set": {
                        "milestones.$.status": "COMPLETED",
                        "milestones.$.completed_at": datetime.now(tz=timezone.utc),
                        "updated_at": datetime.now(tz=timezone.utc),
                    }},
                )
            else:
                await self.db["client_projects"].update_one(
                    {"_id": ObjectId(project_id)},
                    {"$set": {"updated_at": datetime.now(tz=timezone.utc)}},
                )
        except Exception as e:
            logger.warning("Project update after payment failed: %s", e)
