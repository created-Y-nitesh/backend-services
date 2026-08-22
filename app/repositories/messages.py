from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase


class MessageRepository:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.col = db["messages"]
        self.notes_col = db["admin_notes"]

    async def create(self, data: dict) -> str:
        result = await self.col.insert_one(data)
        return str(result.inserted_id)

    async def find_by_project(self, project_id: str, skip=0, limit=50) -> list[dict]:
        cursor = self.col.find({"project_id": project_id}).sort("created_at", 1).skip(skip).limit(limit)
        return await cursor.to_list(limit)

    async def mark_read(self, msg_id: str) -> bool:
        r = await self.col.update_one(
            {"_id": ObjectId(msg_id)},
            {"$set": {"read_at": datetime.now(tz=timezone.utc)}}
        )
        return r.modified_count > 0

    # Admin notes
    async def create_note(self, data: dict) -> str:
        result = await self.notes_col.insert_one(data)
        return str(result.inserted_id)

    async def find_notes(self, project_id: str) -> list[dict]:
        cursor = self.notes_col.find({"project_id": project_id}).sort("created_at", -1)
        return await cursor.to_list(100)
