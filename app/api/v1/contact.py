# ==========================================================================
# CONTACT — stores in MongoDB + syncs to Sheets via Apps Script
# ==========================================================================
from __future__ import annotations
from datetime import datetime, timezone
from fastapi import APIRouter, BackgroundTasks, Request
from pydantic import BaseModel, EmailStr

from app.api.dependencies import DB
from app.core.config import settings
from app.core.limiter import limiter
from app.services.sync_jobs import queue_sync

router = APIRouter(prefix="/contact", tags=["contact"])


class ContactRequest(BaseModel):
    name: str
    email: EmailStr
    message: str
    subject: str = ""
    telegram: str = ""


@router.post("")
@limiter.limit(settings.RATE_LIMIT_CONTACT)
async def submit_contact(request: Request, body: ContactRequest, background_tasks: BackgroundTasks, db: DB):
    doc = {
        "name": body.name,
        "email": body.email,
        "subject": body.subject,
        "message": body.message,
        "telegram": body.telegram,
        "created_at": datetime.now(tz=timezone.utc),
    }
    result = await db["contacts"].insert_one(doc)
    contact_id = str(result.inserted_id)

    # Sync to Sheets via Apps Script — runs after the response is sent;
    # on failure it falls back to a retryable sync job (MongoDB write above
    # has already succeeded regardless of Apps Script availability).
    background_tasks.add_task(queue_sync, db, "contact", contact_id, "add_contact", {
        "contact_id": contact_id,
        "name": body.name,
        "email": body.email,
        "subject": body.subject,
        "message": body.message,
        "telegram": body.telegram,
        "submitted_at": datetime.now(tz=timezone.utc).isoformat(),
    })

    return {"success": True, "data": {"message": "Message received. I'll get back to you soon."}}
