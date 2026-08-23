# ==========================================================================
# ADMIN CERTIFICATIONS — via Apps Script → Google Sheets
# ==========================================================================
from __future__ import annotations
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional

from app.api.dependencies import DB, AdminUser
from app.services.apps_script import AppsScriptService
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


@router.post("", status_code=201)
async def add_cert(body: CertCreate, admin_id: AdminUser, db: DB):
    cert_id = str(uuid.uuid4())[:8]
    data = body.model_dump()
    data["id"] = cert_id
    data["created_at"] = datetime.now(tz=timezone.utc).isoformat()
    data["updated_at"] = datetime.now(tz=timezone.utc).isoformat()
    data["status"] = "active"

    ok = await AppsScriptService.add_certificate(data)
    return {"success": ok, "data": {"cert_id": cert_id,
            "message": "Certification added." if ok else "Queued for sync."}}


@router.put("/{cert_id}")
async def update_cert(cert_id: str, body: CertUpdate, admin_id: AdminUser, db: DB):
    data = {k: v for k, v in body.model_dump().items() if v is not None}
    data["updated_at"] = datetime.now(tz=timezone.utc).isoformat()
    ok = await AppsScriptService.update_certificate(cert_id, data)
    return {"success": True, "data": {"message": "Updated." if ok else "Queued for sync."}}


@router.delete("/{cert_id}")
async def delete_cert(cert_id: str, admin_id: AdminUser, db: DB):
    ok = await AppsScriptService.delete_certificate(cert_id)
    return {"success": True, "data": {"message": "Deleted." if ok else "Queued for sync."}}
