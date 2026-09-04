# ==========================================================================
# PAYMENTS — Razorpay order creation + webhook + admin view
# ==========================================================================
from __future__ import annotations
import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel

from app.api.dependencies import DB, CurrentUser, AdminUser
from app.repositories.payments import PaymentRepository
from app.repositories.projects import ClientProjectRepository
from app.services.payments.provider import get_payment_provider
from app.services.payments.webhooks import WebhookProcessor
from app.core.config import settings
from app.core.exceptions import NotFoundError, ForbiddenError, PaymentError, ValidationError

logger = logging.getLogger(__name__)
router = APIRouter(tags=["payments"])


class CreatePaymentRequest(BaseModel):
    project_id: str
    milestone_id: str | None = None


@router.post("/payments/create-order")
async def create_payment_order(body: CreatePaymentRequest, user_id: CurrentUser, db: DB):
    proj_repo = ClientProjectRepository(db)
    pay_repo = PaymentRepository(db)

    proj = await proj_repo.find_by_id(body.project_id)
    if not proj:
        raise NotFoundError("Project")
    if proj["client_id"] != user_id:
        raise ForbiddenError()

    # Amount calculated server-side — never trust frontend
    amount = proj.get("amount", 0.0)
    if body.milestone_id:
        milestone = next((m for m in proj.get("milestones", []) if m["id"] == body.milestone_id), None)
        if not milestone:
            raise NotFoundError("Milestone")
        amount = milestone.get("amount", 0.0)

    if amount <= 0:
        raise ValidationError("Invalid payment amount.")

    idempotency_key = f"pay_{user_id}_{body.project_id}_{body.milestone_id or 'full'}_{uuid.uuid4().hex[:8]}"

    existing = await pay_repo.find_by_idempotency_key(idempotency_key)
    if existing and existing.get("status") not in ("FAILED", "CANCELLED"):
        existing["_id"] = str(existing["_id"])
        return {"success": True, "data": existing}

    provider = get_payment_provider()
    try:
        order = await provider.create_order(amount, proj.get("currency", "INR"), idempotency_key)
    except Exception as e:
        raise PaymentError(f"Could not create payment order: {e}")

    pay_data = {
        "provider": "razorpay",
        "client_id": user_id,
        "project_id": body.project_id,
        "milestone_id": body.milestone_id,
        "amount": amount,
        "currency": proj.get("currency", "INR"),
        "status": "CREATED",
        "order_reference": order.get("id"),
        "provider_reference": None,
        "idempotency_key": idempotency_key,
        "telegram_notified_at": None,
        "metadata": {"milestone_id": body.milestone_id},
        "created_at": datetime.now(tz=timezone.utc),
        "updated_at": datetime.now(tz=timezone.utc),
    }
    pid = await pay_repo.create(pay_data)
    return {"success": True, "data": {
        "payment_id": pid,
        "order_id": order.get("id"),
        "amount": amount,
        "currency": proj.get("currency", "INR"),
        "key": settings.PAYMENT_PUBLIC_KEY,
    }}


@router.get("/payments")
async def list_payments(user_id: CurrentUser, db: DB, page: int = 1):
    pay_repo = PaymentRepository(db)
    skip = (page - 1) * 20
    payments = await pay_repo.find_by_client(user_id, skip=skip)
    for p in payments:
        p["_id"] = str(p["_id"])
        p.pop("telegram_notified_at", None)  # Internal field
    return {"success": True, "data": payments}


@router.get("/admin/payments")
async def admin_list_payments(admin_id: AdminUser, db: DB, page: int = 1, status: str | None = None):
    pay_repo = PaymentRepository(db)
    skip = (page - 1) * 20
    payments = await pay_repo.list_all(skip=skip, status=status)
    # Enrich with client info
    from bson import ObjectId
    for p in payments:
        p["_id"] = str(p["_id"])
        try:
            user = await db["users"].find_one(
                {"_id": ObjectId(p["client_id"])},
                {"name": 1, "email": 1, "telegram_username": 1}
            )
            if user:
                p["client_name"] = user.get("name", "")
                p["client_email"] = user.get("email", "")
                p["client_telegram"] = user.get("telegram_username", "")
        except Exception:
            pass
    return {"success": True, "data": payments}


@router.post("/webhooks/payment/{provider}")
async def payment_webhook(
    provider: str, request: Request, background_tasks: BackgroundTasks, db: DB,
):
    # 1. Read the RAW body — never re-parse/re-serialize before verifying.
    payload = await request.body()
    signature = request.headers.get("X-Razorpay-Signature", "")

    if provider.lower() != "razorpay":
        raise HTTPException(status_code=400, detail="Unsupported payment provider.")

    processor = WebhookProcessor(db)

    # 2. Verify signature BEFORE parsing JSON.
    if not signature or not processor.verify_signature(payload, signature):
        logger.warning("Rejected webhook: invalid or missing signature.")
        raise HTTPException(status_code=400, detail="Invalid signature.")

    # 3. Only now parse JSON.
    try:
        event = json.loads(payload)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload.")

    event_type = event.get("event", "")
    if not event_type:
        raise HTTPException(status_code=400, detail="Missing event type.")

    # 4. Persist a dedup record for this event, then return 200 immediately.
    #    Business logic (Mongo updates, Telegram) runs in the background so
    #    Razorpay is never blocked waiting on it.
    event_id = event.get("id") or f"{event_type}:{hashlib.sha256(payload).hexdigest()}"
    is_new = await processor.record_event(event_id, event_type, event)
    if is_new:
        background_tasks.add_task(processor.process_event, event_id, event_type, event)

    # 5. Acknowledge the verified webhook. Always 200 for a validly-signed,
    #    well-formed event — internal processing outcome is tracked
    #    separately in the webhook_events collection, never surfaced here.
    return {"status": "ok"}
