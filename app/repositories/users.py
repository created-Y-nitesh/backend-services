# ==========================================================================
# USER REPOSITORY
# ==========================================================================
from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.user import UserDB


class UserRepository:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.col = db["users"]

    async def create(self, data: dict) -> str:
        result = await self.col.insert_one(data)
        return str(result.inserted_id)

    async def find_by_email(self, email: str) -> Optional[dict]:
        return await self.col.find_one({"email": email.lower()})

    async def find_by_id(self, user_id: str) -> Optional[dict]:
        try:
            return await self.col.find_one({"_id": ObjectId(user_id)})
        except Exception:
            return None

    async def find_by_verification_token(self, token_hash: str) -> Optional[dict]:
        return await self.col.find_one({"verification_token_hash": token_hash})

    async def find_by_reset_token(self, token_hash: str) -> Optional[dict]:
        return await self.col.find_one({
            "reset_token_hash": token_hash,
            "reset_token_expires": {"$gt": datetime.now(tz=timezone.utc)},
        })

    async def update(self, user_id: str, data: dict) -> bool:
        data["updated_at"] = datetime.now(tz=timezone.utc)
        result = await self.col.update_one({"_id": ObjectId(user_id)}, {"$set": data})
        return result.modified_count > 0

    async def list_all(self, skip: int = 0, limit: int = 20, role: Optional[str] = None) -> list[dict]:
        query: dict = {}
        if role:
            query["role"] = role
        cursor = self.col.find(query, {"password_hash": 0}).sort("created_at", -1).skip(skip).limit(limit)
        return await cursor.to_list(limit)

    async def count(self, role: Optional[str] = None) -> int:
        query: dict = {}
        if role:
            query["role"] = role
        return await self.col.count_documents(query)

    async def email_exists(self, email: str) -> bool:
        doc = await self.col.find_one({"email": email.lower()}, {"_id": 1})
        return doc is not None
