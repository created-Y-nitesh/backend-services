# ==========================================================================
# SYNC JOBS — MongoDB-backed retry queue for Apps Script failures
# ==========================================================================
from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import Optional
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)


class SyncJobRepository:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.col = db["sync_jobs"]

    async def create(self, entity_type: str, entity_id: str, action: str, payload: dict) -> str:
        doc = {
            "entity_type": entity_type,
            "entity_id": entity_id,
            "action": action,
            "payload": payload,
            "status": "PENDING",
            "retry_count": 0,
            "last_attempt": None,
            "last_error": None,
            "created_at": datetime.now(tz=timezone.utc),
            "updated_at": datetime.now(tz=timezone.utc),
        }
        result = await self.col.insert_one(doc)
        return str(result.inserted_id)

    async def mark_success(self, job_id: str) -> None:
        from bson import ObjectId
        await self.col.update_one(
            {"_id": ObjectId(job_id)},
            {"$set": {"status": "SUCCESS", "updated_at": datetime.now(tz=timezone.utc)}},
        )

    async def mark_failed(self, job_id: str, error: str) -> None:
        from bson import ObjectId
        await self.col.update_one(
            {"_id": ObjectId(job_id)},
            {"$set": {"status": "FAILED", "last_error": error,
                      "last_attempt": datetime.now(tz=timezone.utc),
                      "updated_at": datetime.now(tz=timezone.utc)},
             "$inc": {"retry_count": 1}},
        )

    async def list_pending(self, limit: int = 50) -> list[dict]:
        cursor = self.col.find({"status": {"$in": ["PENDING", "FAILED"]},
                                "retry_count": {"$lt": 5}})\
            .sort("created_at", 1).limit(limit)
        return await cursor.to_list(limit)


async def queue_sync(db: AsyncIOMotorDatabase, entity_type: str,
                     entity_id: str, action: str, payload: dict) -> Optional[str]:
    """Queue a sync job. Attempt immediately; on failure save for retry."""
    from app.services.apps_script import _call
    try:
        ok = await _call(action, payload)
        if ok:
            return None  # No job needed
    except Exception as e:
        logger.warning("Immediate sync failed, queuing: %s", e)

    repo = SyncJobRepository(db)
    job_id = await repo.create(entity_type, entity_id, action, payload)
    logger.info("Sync job queued: %s / %s / %s", entity_type, action, job_id)
    return job_id
