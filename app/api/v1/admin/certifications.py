# ==========================================================================
# ADMIN CERTIFICATIONS — MongoDB is the source of truth; Apps Script/Sheets
# is a secondary mirror synced after every write.
# ==========================================================================
from __future__ import annotations
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel
from typing import Optional

from app.api.dependencies import DB, AdminUser
from app.services.sync_jobs import queue_sync
from app.core.exceptions import NotFoundError

router = APIRouter(prefix="/admin/certifications", tags=["admin"])


class CertCreate(BaseModel):
    title: str
    issuer: str
    description: str = ""
    issue_date: str = ""
    credential_id: str = ""
    credential_url: str = ""
    image_url: str = ""
    verification_url: str = ""
    category: str = ""
    featured: bool = False
    display_order: int = 0


class CertUpdate(BaseModel):
    title: Optional[str] = None
    issuer: Optional[str] = None
    description: Optional[str] = None
    issue_date: Optional[str] = None
    credential_id: Optional[str] = None
    credential_url: Optional[str] = None
    image_url: Optional[str] = None
    verification_url: Optional[str] = None
    category: Optional[str] = None
    featured: Optional[bool] = None
    display_order: Optional[int] = None
    status: Optional[str] = None


@router.get("")
async def list_certs(admin_id: AdminUser, db: DB):
    cursor = db["certifications"].find({}).sort("display_order", 1)
    certs = await cursor.to_list(200)
    for c in certs:
        c["_id"] = str(c["_id"])
    return {"success": True, "data": certs}


@router.post("", status_code=201)
async def add_cert(body: CertCreate, admin_id: AdminUser, background_tasks: BackgroundTasks, db: DB):
    cert_id = str(uuid.uuid4())[:8]
    now = datetime.now(tz=timezone.utc).isoformat()
    data = body.model_dump()
    data.update({"id": cert_id, "status": "active", "created_at": now, "updated_at": now})

    # MongoDB is the source of truth — write here first.
    await db["certifications"].insert_one(dict(data))

    # Mirror to Google Sheets via Apps Script; queued for retry on failure.
    background_tasks.add_task(queue_sync, db, "certificate", cert_id, "add_certificate", data)

    return {"success": True, "data": {"cert_id": cert_id, "message": "Certification added."}}


@router.put("/{cert_id}")
async def update_cert(cert_id: str, body: CertUpdate, admin_id: AdminUser, background_tasks: BackgroundTasks, db: DB):
    existing = await db["certifications"].find_one({"id": cert_id})
    if not existing:
        raise NotFoundError("Certification")

    data = {k: v for k, v in body.model_dump().items() if v is not None}
    data["updated_at"] = datetime.now(tz=timezone.utc).isoformat()

    await db["certifications"].update_one({"id": cert_id}, {"$set": data})

    background_tasks.add_task(
        queue_sync, db, "certificate", cert_id, "update_certificate", {"cert_id": cert_id, **data},
    )

    return {"success": True, "data": {"message": "Updated."}}


@router.delete("/{cert_id}")
async def delete_cert(cert_id: str, admin_id: AdminUser, background_tasks: BackgroundTasks, db: DB):
    result = await db["certifications"].delete_one({"id": cert_id})
    if result.deleted_count == 0:
        raise NotFoundError("Certification")

    background_tasks.add_task(queue_sync, db, "certificate", cert_id, "delete_certificate", {"cert_id": cert_id})

    return {"success": True, "data": {"message": "Deleted."}}
