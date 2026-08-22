from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase


class PaymentRepository:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.col = db["payments"]

    async def create(self, data: dict) -> str:
        result = await self.col.insert_one(data)
        return str(result.inserted_id)

    async def find_by_id(self, pid: str) -> Optional[dict]:
        try:
            return await self.col.find_one({"_id": ObjectId(pid)})
        except Exception:
            return None

    async def find_by_order_ref(self, order_ref: str) -> Optional[dict]:
        return await self.col.find_one({"order_reference": order_ref})

    async def find_by_provider_ref(self, ref: str) -> Optional[dict]:
        return await self.col.find_one({"provider_reference": ref})

    async def find_by_idempotency_key(self, key: str) -> Optional[dict]:
        return await self.col.find_one({"idempotency_key": key})

    async def find_by_client(self, client_id: str, skip=0, limit=20) -> list[dict]:
        cursor = self.col.find({"client_id": client_id}).sort("created_at", -1).skip(skip).limit(limit)
        return await cursor.to_list(limit)

    async def list_all(self, skip=0, limit=20, status: Optional[str] = None) -> list[dict]:
        q: dict = {}
        if status:
            q["status"] = status
        cursor = self.col.find(q).sort("created_at", -1).skip(skip).limit(limit)
        return await cursor.to_list(limit)

    async def update(self, pid: str, data: dict) -> bool:
        data["updated_at"] = datetime.now(tz=timezone.utc)
        r = await self.col.update_one({"_id": ObjectId(pid)}, {"$set": data})
        return r.modified_count > 0

    async def sum_successful(self) -> float:
        pipeline = [
            {"$match": {"status": "SUCCESS"}},
            {"$group": {"_id": None, "total": {"$sum": "$amount"}}}
        ]
        result = await self.col.aggregate(pipeline).to_list(1)
        return result[0]["total"] if result else 0.0

    async def count(self, status: Optional[str] = None) -> int:
        q: dict = {}
        if status:
            q["status"] = status
        return await self.col.count_documents(q)
