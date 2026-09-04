# ==========================================================================
# DATABASE — Motor async MongoDB connection + index initialisation
# ==========================================================================
from __future__ import annotations
import asyncio
import logging
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING, IndexModel

from app.core.config import settings

logger = logging.getLogger(__name__)

_client: AsyncIOMotorClient | None = None
_db: AsyncIOMotorDatabase | None = None
_client_loop: asyncio.AbstractEventLoop | None = None
_indexes_ready = False


def _current_loop() -> asyncio.AbstractEventLoop | None:
    try:
        return asyncio.get_running_loop()
    except RuntimeError:
        return None


def _build_client() -> AsyncIOMotorClient:
    return AsyncIOMotorClient(
        settings.MONGODB_URI,
        serverSelectionTimeoutMS=settings.MONGO_TIMEOUT_MS,
        connectTimeoutMS=settings.MONGO_TIMEOUT_MS,
        # A serverless invocation handles one request; a big pool just
        # burns Atlas connection slots across concurrent cold starts.
        maxPoolSize=10,
        minPoolSize=0,
        maxIdleTimeMS=30_000,
        retryWrites=True,
    )


def _ensure_client() -> AsyncIOMotorClient:
    """Create (or recreate) the Motor client bound to the running loop.

    On Vercel the ASGI app is not guaranteed to keep one event loop across
    invocations, and a Motor client cached from a previous, closed loop
    raises "attached to a different loop" on its first operation. Rebinding
    when the loop changes keeps the same code correct under uvicorn (one
    long-lived loop) and under a serverless handler.
    """
    global _client, _db, _client_loop, _indexes_ready
    loop = _current_loop()
    if _client is None or (loop is not None and _client_loop is not loop):
        if _client is not None:
            try:
                _client.close()
            except Exception:  # pragma: no cover - best effort
                pass
            _indexes_ready = False
        _client = _build_client()
        _db = _client[settings.MONGODB_DATABASE]
        _client_loop = loop
        logger.info("MongoDB client initialised (db=%s)", settings.MONGODB_DATABASE)
    return _client


def get_client() -> AsyncIOMotorClient:
    return _ensure_client()


def get_db() -> AsyncIOMotorDatabase:
    _ensure_client()
    assert _db is not None
    return _db


async def connect_db() -> None:
    """Eagerly open and verify the connection.

    Called from the app lifespan for local/Docker runs. It must never raise:
    on Vercel a startup failure takes down every route (including /health,
    which is exactly where you want to see the error message), and Motor
    connects lazily anyway.
    """
    global _indexes_ready
    _ensure_client()
    try:
        await get_client().admin.command("ping")
        logger.info("MongoDB connected ✓")
    except Exception as exc:
        logger.error("MongoDB not reachable at startup: %s", exc)
        return

    if settings.AUTO_CREATE_INDEXES and not _indexes_ready:
        try:
            await _create_indexes()
            _indexes_ready = True
        except Exception as exc:
            logger.warning("Index creation skipped: %s", exc)


async def disconnect_db() -> None:
    global _client, _db, _client_loop, _indexes_ready
    if _client:
        _client.close()
        _client = None
        _db = None
        _client_loop = None
        _indexes_ready = False
        logger.info("MongoDB disconnected")


async def ping() -> str:
    """Used by /health — never raises."""
    try:
        await get_client().admin.command("ping")
        return "ok"
    except Exception as exc:
        logger.warning("MongoDB ping failed: %s", exc)
        return "error"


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
