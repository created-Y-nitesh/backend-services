# ==========================================================================
# DATABASE — Motor async MongoDB connection + index initialisation
# ==========================================================================
from __future__ import annotations
import logging
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING, IndexModel

from app.core.config import settings

logger = logging.getLogger(__name__)

_client: AsyncIOMotorClient | None = None
_db: AsyncIOMotorDatabase | None = None


def get_client() -> AsyncIOMotorClient:
    if _client is None:
        raise RuntimeError("Database not initialised. Call connect_db() first.")
    return _client


def get_db() -> AsyncIOMotorDatabase:
    if _db is None:
        raise RuntimeError("Database not initialised. Call connect_db() first.")
    return _db


async def connect_db() -> None:
    global _client, _db
    logger.info("Connecting to MongoDB …")
    _client = AsyncIOMotorClient(
        settings.MONGODB_URI,
        serverSelectionTimeoutMS=5000,
        maxPoolSize=50,
        minPoolSize=5,
    )
    _db = _client[settings.MONGODB_DATABASE]
    # Ping to verify
    await _client.admin.command("ping")
    logger.info("MongoDB connected ✓")
    await _create_indexes()


async def disconnect_db() -> None:
    global _client, _db
    if _client:
        _client.close()
        _client = None
        _db = None
        logger.info("MongoDB disconnected")


async def _create_indexes() -> None:
    db = get_db()
    index_map: dict[str, list[IndexModel]] = {
        "users": [
            IndexModel([("email", ASCENDING)], unique=True, name="email_unique"),
            IndexModel([("role", ASCENDING)], name="role"),
            IndexModel([("is_active", ASCENDING)], name="is_active"),
            IndexModel([("created_at", DESCENDING)], name="created_at_desc"),
        ],
        "project_requests": [
            IndexModel([("client_id", ASCENDING)], name="client_id"),
            IndexModel([("status", ASCENDING)], name="status"),
            IndexModel([("created_at", DESCENDING)], name="created_at_desc"),
        ],
        "client_projects": [
            IndexModel([("client_id", ASCENDING)], name="client_id"),
            IndexModel([("status", ASCENDING)], name="status"),
            IndexModel([("request_id", ASCENDING)], name="request_id"),
            IndexModel([("created_at", DESCENDING)], name="created_at_desc"),
        ],
        "portfolio_projects": [
            IndexModel([("slug", ASCENDING)], unique=True, name="slug_unique"),
            IndexModel([("featured", ASCENDING)], name="featured"),
            IndexModel([("status", ASCENDING)], name="status"),
            IndexModel([("display_order", ASCENDING)], name="display_order"),
        ],
        "messages": [
            IndexModel([("project_id", ASCENDING)], name="project_id"),
            IndexModel([("sender_id", ASCENDING)], name="sender_id"),
            IndexModel([("created_at", ASCENDING)], name="created_at"),
        ],
        "notifications": [
            IndexModel([("user_id", ASCENDING)], name="user_id"),
            IndexModel([("read", ASCENDING)], name="read"),
            IndexModel([("created_at", DESCENDING)], name="created_at_desc"),
        ],
        "payments": [
            IndexModel([("client_id", ASCENDING)], name="client_id"),
            IndexModel([("project_id", ASCENDING)], name="project_id"),
            IndexModel([("status", ASCENDING)], name="status"),
            IndexModel([("provider_reference", ASCENDING)], sparse=True, name="provider_ref"),
            IndexModel([("order_reference", ASCENDING)], sparse=True, unique=True, name="order_ref_unique"),
        ],
        "quotes": [
            IndexModel([("request_id", ASCENDING)], name="request_id"),
            IndexModel([("client_id", ASCENDING)], name="client_id"),
            IndexModel([("status", ASCENDING)], name="status"),
        ],
        "contacts": [
            IndexModel([("email", ASCENDING)], name="email"),
            IndexModel([("created_at", DESCENDING)], name="created_at_desc"),
        ],
        "certifications": [
            IndexModel([("id", ASCENDING)], unique=True, name="cert_id_unique"),
            IndexModel([("status", ASCENDING)], name="status"),
            IndexModel([("display_order", ASCENDING)], name="display_order"),
        ],
        "webhook_events": [
            IndexModel([("event_id", ASCENDING)], unique=True, name="event_id_unique"),
            IndexModel([("received_at", DESCENDING)], name="received_at_desc"),
        ],
        "sync_jobs": [
            IndexModel([("status", ASCENDING)], name="status"),
            IndexModel([("entity_type", ASCENDING), ("entity_id", ASCENDING)], name="entity"),
            IndexModel([("created_at", DESCENDING)], name="created_at_desc"),
        ],
        "audit_logs": [
            IndexModel([("admin_id", ASCENDING)], name="admin_id"),
            IndexModel([("action", ASCENDING)], name="action"),
            IndexModel([("created_at", DESCENDING)], name="created_at_desc"),
        ],
        "ai_conversations": [
            IndexModel([("user_id", ASCENDING)], name="user_id"),
            IndexModel([("created_at", DESCENDING)], name="created_at_desc"),
        ],
        "refresh_tokens": [
            IndexModel([("user_id", ASCENDING)], name="user_id"),
            IndexModel([("token_hash", ASCENDING)], unique=True, name="token_hash_unique"),
            IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl_expire"),
        ],
    }
    for collection_name, indexes in index_map.items():
        try:
            await db[collection_name].create_indexes(indexes)
        except Exception as exc:
            logger.warning("Index creation warning for %s: %s", collection_name, exc)
    logger.info("MongoDB indexes ensured ✓")
