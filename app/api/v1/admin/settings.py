from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, Any
from app.api.dependencies import DB, AdminUser

router = APIRouter(prefix="/admin/settings", tags=["admin"])


class SiteConfigUpdate(BaseModel):
    hero_title: Optional[str] = None; hero_subtitle: Optional[str] = None
    availability_status: Optional[str] = None; cta_text: Optional[str] = None
    contact_email: Optional[str] = None; telegram_handle: Optional[str] = None
    ai_enabled: Optional[bool] = None; ai_model: Optional[str] = None
    ai_temperature: Optional[float] = None; ai_max_tokens: Optional[int] = None
    ai_system_instructions: Optional[str] = None


@router.get("")
async def get_config(admin_id: AdminUser, db: DB):
    doc = await db["site_config"].find_one({"key": "main"})
    if doc: doc["_id"] = str(doc["_id"])
    return {"success": True, "data": doc or {}}


@router.put("")
async def update_config(body: SiteConfigUpdate, admin_id: AdminUser, db: DB):
    from datetime import datetime, timezone
    update = {k: v for k, v in body.model_dump().items() if v is not None}
    update["updated_at"] = datetime.now(tz=timezone.utc)
    await db["site_config"].update_one({"key": "main"}, {"$set": update}, upsert=True)
    return {"success": True, "data": {"message": "Settings updated."}}


@router.get("/analytics")
async def get_analytics(admin_id: AdminUser, db: DB):
    events_cursor = db["analytics_events"].find({}).sort("created_at", -1).limit(100)
    events = await events_cursor.to_list(100)
    for e in events: e["_id"] = str(e["_id"])
    return {"success": True, "data": events}
