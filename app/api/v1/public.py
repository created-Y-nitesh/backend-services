# ==========================================================================
# PUBLIC ROUTES — no auth required
# Certifications now served from MongoDB (synced there via Apps Script)
# ==========================================================================
from __future__ import annotations
from fastapi import APIRouter
from app.api.dependencies import DB
from app.repositories.projects import PortfolioProjectRepository, ClientProjectRepository
from app.core.exceptions import NotFoundError

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/projects")
async def list_projects(db: DB, page: int = 1, limit: int = 12, category: str | None = None):
    repo = PortfolioProjectRepository(db)
    # "all" is the frontend filter bar's sentinel for "no category filter".
    if category in ("all", ""):
        category = None
    page = max(page, 1)
    limit = max(1, min(limit, 50))
    skip = (page - 1) * limit
    projects = await repo.list_published(skip=skip, limit=limit, category=category)
    total = await repo.count(published_only=True, category=category)
    cleaned = [{k: v for k, v in p.items() if k != "admin_note"} for p in projects]
    for p in cleaned:
        if "_id" in p: p["_id"] = str(p["_id"])
    return {"success": True, "data": cleaned, "pagination": {"page": page, "limit": limit, "total": total}}


@router.get("/projects/featured")
async def featured_projects(db: DB):
    repo = PortfolioProjectRepository(db)
    projects = await repo.list_featured()
    cleaned = [{k: v for k, v in p.items() if k != "admin_note"} for p in projects]
    for p in cleaned:
        if "_id" in p: p["_id"] = str(p["_id"])
    return {"success": True, "data": cleaned}


@router.get("/projects/{slug}")
async def get_project(slug: str, db: DB):
    repo = PortfolioProjectRepository(db)
    p = await repo.find_by_slug(slug)
    if not p:
        raise NotFoundError("Project")
    p["_id"] = str(p["_id"])
    return {"success": True, "data": p}


@router.get("/certifications")
async def list_certifications(db: DB):
    """Certifications are stored in MongoDB (synced from Apps Script/Sheets)."""
    cursor = db["certifications"].find({"status": "active"}).sort("display_order", 1)
    certs = await cursor.to_list(100)
    for c in certs:
        c["_id"] = str(c["_id"])
    return {"success": True, "data": certs}


@router.get("/services")
async def list_services(db: DB):
    cursor = db["services"].find({"active": True}).sort("display_order", 1)
    services = await cursor.to_list(50)
    for s in services:
        s["_id"] = str(s["_id"])
    return {"success": True, "data": services}


@router.get("/testimonials")
async def list_testimonials(db: DB):
    cursor = db["testimonials"].find({"status": "approved"}).sort("display_order", 1)
    items = await cursor.to_list(20)
    for t in items:
        t["_id"] = str(t["_id"])
    return {"success": True, "data": items}


@router.get("/faqs")
async def list_faqs(db: DB):
    cursor = db["faqs"].find({"published": True}).sort("display_order", 1)
    items = await cursor.to_list(50)
    for f in items:
        f["_id"] = str(f["_id"])
    return {"success": True, "data": items}


@router.get("/site-config")
async def site_config(db: DB):
    doc = await db["site_config"].find_one({"key": "main"})
    if doc:
        doc["_id"] = str(doc["_id"])
    return {"success": True, "data": doc or {}}


@router.get("/stats")
async def public_stats(db: DB):
    portfolio_count = await PortfolioProjectRepository(db).count(published_only=True)
    completed = await ClientProjectRepository(db).count(status="COMPLETED")
    return {"success": True, "data": {"portfolio_projects": portfolio_count, "completed_projects": completed}}
