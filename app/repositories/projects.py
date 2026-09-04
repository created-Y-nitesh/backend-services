from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase


class PortfolioProjectRepository:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.col = db["portfolio_projects"]

    async def create(self, data: dict) -> str:
        result = await self.col.insert_one(data)
        return str(result.inserted_id)

    async def find_by_id(self, pid: str) -> Optional[dict]:
        try:
            return await self.col.find_one({"_id": ObjectId(pid)})
        except Exception:
            return None

    async def find_by_slug(self, slug: str) -> Optional[dict]:
        return await self.col.find_one({"slug": slug})

    async def list_published(self, skip=0, limit=20, category: Optional[str] = None) -> list[dict]:
        q: dict = {"status": "PUBLISHED"}
        if category:
            q["category"] = category
        cursor = self.col.find(q).sort("display_order", 1).skip(skip).limit(limit)
        return await cursor.to_list(limit)

    async def list_featured(self) -> list[dict]:
        cursor = self.col.find({"status": "PUBLISHED", "featured": True}).sort("display_order", 1)
        return await cursor.to_list(10)

    async def list_all(self, skip=0, limit=20) -> list[dict]:
        cursor = self.col.find({}).sort("created_at", -1).skip(skip).limit(limit)
        return await cursor.to_list(limit)

    async def update(self, pid: str, data: dict) -> bool:
        data["updated_at"] = datetime.now(tz=timezone.utc)
        r = await self.col.update_one({"_id": ObjectId(pid)}, {"$set": data})
        return r.modified_count > 0

    async def delete(self, pid: str) -> bool:
        r = await self.col.delete_one({"_id": ObjectId(pid)})
        return r.deleted_count > 0

    async def count(self, published_only: bool = False, category: Optional[str] = None) -> int:
        """Total document count. The public listing must pass
        published_only=True, otherwise its pagination total counts DRAFT and
        ARCHIVED projects that the list itself never returns."""
        q: dict = {}
        if published_only:
            q["status"] = "PUBLISHED"
        if category:
            q["category"] = category
        return await self.col.count_documents(q)


class ClientProjectRepository:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.col = db["client_projects"]

    async def create(self, data: dict) -> str:
        result = await self.col.insert_one(data)
        return str(result.inserted_id)

    async def find_by_id(self, pid: str) -> Optional[dict]:
        try:
            return await self.col.find_one({"_id": ObjectId(pid)})
        except Exception:
            return None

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

    async def count(self, status: Optional[str] = None) -> int:
        q: dict = {}
        if status:
            q["status"] = status
        return await self.col.count_documents(q)


class ProjectRequestRepository:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.col = db["project_requests"]

    async def create(self, data: dict) -> str:
        result = await self.col.insert_one(data)
        return str(result.inserted_id)

    async def find_by_id(self, rid: str) -> Optional[dict]:
        try:
            return await self.col.find_one({"_id": ObjectId(rid)})
        except Exception:
            return None

    async def find_by_client(self, client_id: str, skip=0, limit=20) -> list[dict]:
        cursor = self.col.find({"client_id": client_id}).sort("created_at", -1).skip(skip).limit(limit)
        return await cursor.to_list(limit)

    async def list_all(self, skip=0, limit=20, status: Optional[str] = None) -> list[dict]:
        q: dict = {}
        if status:
            q["status"] = status
        cursor = self.col.find(q).sort("created_at", -1).skip(skip).limit(limit)
        return await cursor.to_list(limit)

    async def update(self, rid: str, data: dict) -> bool:
        data["updated_at"] = datetime.now(tz=timezone.utc)
        r = await self.col.update_one({"_id": ObjectId(rid)}, {"$set": data})
        return r.modified_count > 0

    async def count(self, status: Optional[str] = None) -> int:
        q: dict = {}
        if status:
            q["status"] = status
        return await self.col.count_documents(q)
