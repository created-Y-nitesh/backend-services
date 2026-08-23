# ==========================================================================
# ADMIN SYNC JOBS — view Google Apps Script sync status
# ==========================================================================
from __future__ import annotations
from fastapi import APIRouter
from app.api.dependencies import DB, AdminUser

router = APIRouter(prefix="/admin/sync-jobs", tags=["admin"])


@router.get("")
async def list_sync_jobs(admin_id: AdminUser, db: DB, limit: int = 100):
    from bson import ObjectId
    cursor = db["sync_jobs"].find().sort("created_at", -1).limit(limit)
    jobs = await cursor.to_list(limit)
    for j in jobs:
        j["_id"] = str(j["_id"])

    total = await db["sync_jobs"].count_documents({})
    pending = await db["sync_jobs"].count_documents({"status": "PENDING"})
    failed = await db["sync_jobs"].count_documents({"status": "FAILED"})
    success = await db["sync_jobs"].count_documents({"status": "SUCCESS"})

    return {"success": True, "data": {
        "jobs": jobs,
        "stats": {
            "total": total,
            "pending": pending,
            "failed": failed,
            "success": success,
        }
    }}
