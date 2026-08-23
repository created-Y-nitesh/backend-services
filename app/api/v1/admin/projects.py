# ==========================================================================
# ADMIN PROJECTS — project requests + client projects management
# ==========================================================================
from __future__ import annotations
from datetime import datetime, timezone
from fastapi import APIRouter
from app.api.dependencies import DB, AdminUser
from app.repositories.projects import PortfolioProjectRepository, ClientProjectRepository, ProjectRequestRepository
from app.schemas.project import PortfolioProjectCreate, PortfolioProjectUpdate
from app.core.exceptions import NotFoundError, ConflictError
from app.services.notification import NotificationService
from app.utils.ids import slugify

router = APIRouter(prefix="/admin", tags=["admin"])


# ── Portfolio Projects ────────────────────────────────────────────────────
@router.get("/projects/portfolio")
async def list_portfolio(admin_id: AdminUser, db: DB, page: int = 1, limit: int = 20):
    repo = PortfolioProjectRepository(db)
    projects = await repo.list_all(skip=(page-1)*limit, limit=limit)
    for p in projects: p["_id"] = str(p["_id"])
    return {"success": True, "data": projects}


@router.post("/projects/portfolio", status_code=201)
async def create_portfolio(body: PortfolioProjectCreate, admin_id: AdminUser, db: DB):
    repo = PortfolioProjectRepository(db)
    slug = body.slug or slugify(body.title)
    existing = await repo.find_by_slug(slug)
    if existing: raise ConflictError("A project with this slug already exists.")
    data = body.model_dump()
    data.update({"slug": slug, "status": "DRAFT",
                 "created_at": datetime.now(tz=timezone.utc), "updated_at": datetime.now(tz=timezone.utc)})
    pid = await repo.create(data)
    return {"success": True, "data": {"project_id": pid}}


@router.put("/projects/portfolio/{project_id}")
async def update_portfolio(project_id: str, body: PortfolioProjectUpdate, admin_id: AdminUser, db: DB):
    repo = PortfolioProjectRepository(db)
    proj = await repo.find_by_id(project_id)
    if not proj: raise NotFoundError("Project")
    update_data = {k: v for k, v in body.model_dump().items() if v is not None}
    await repo.update(project_id, update_data)
    return {"success": True, "data": {"message": "Project updated."}}


@router.delete("/projects/portfolio/{project_id}")
async def delete_portfolio(project_id: str, admin_id: AdminUser, db: DB):
    repo = PortfolioProjectRepository(db)
    ok = await repo.delete(project_id)
    if not ok: raise NotFoundError("Project")
    return {"success": True, "data": {"message": "Project deleted."}}


# ── Client Projects ───────────────────────────────────────────────────────
@router.get("/projects/client")
async def list_client_projects(admin_id: AdminUser, db: DB, page: int = 1, limit: int = 20, status: str | None = None):
    repo = ClientProjectRepository(db)
    projects = await repo.list_all(skip=(page-1)*limit, limit=limit, status=status)
    # Enrich with client + payment info
    from bson import ObjectId
    from app.repositories.payments import PaymentRepository
    pay_repo = PaymentRepository(db)
    for p in projects:
        p["_id"] = str(p["_id"])
        try:
            user = await db["users"].find_one(
                {"_id": ObjectId(p.get("client_id", ""))},
                {"name": 1, "email": 1, "telegram_username": 1}
            )
            if user:
                p["client_name"] = user.get("name", "")
                p["client_email"] = user.get("email", "")
                p["client_telegram"] = user.get("telegram_username", "")
        except Exception:
            pass
        # Latest payment for this project
        try:
            payments = await pay_repo.find_by_client(p.get("client_id", ""), skip=0, limit=100)
            proj_payments = [pay for pay in payments if pay.get("project_id") == str(p.get("_id", p.get("id", "")))]
            if proj_payments:
                latest = proj_payments[0]
                p["latest_payment_status"] = latest.get("status")
                p["latest_payment_amount"] = latest.get("amount")
                p["latest_order_id"] = latest.get("order_reference")
                p["latest_payment_id"] = latest.get("provider_reference")
        except Exception:
            pass
    return {"success": True, "data": projects}


@router.patch("/projects/client/{project_id}/status")
async def update_project_status(project_id: str, status: str, progress: int | None = None,
                                admin_id: AdminUser = None, db: DB = None):
    repo = ClientProjectRepository(db)
    proj = await repo.find_by_id(project_id)
    if not proj: raise NotFoundError("Project")
    update: dict = {"status": status}
    if progress is not None: update["progress"] = progress
    await repo.update(project_id, update)
    notif = NotificationService(db)
    await notif.notify_project_status(proj["client_id"], proj["title"], status)
    return {"success": True, "data": {"message": "Status updated."}}


# ── Request management ────────────────────────────────────────────────────
@router.get("/requests")
async def list_all_requests(admin_id: AdminUser, db: DB, page: int = 1, limit: int = 20, status: str | None = None):
    repo = ProjectRequestRepository(db)
    requests = await repo.list_all(skip=(page-1)*limit, limit=limit, status=status)
    for r in requests: r["_id"] = str(r["_id"])
    return {"success": True, "data": requests}


@router.patch("/requests/{request_id}/status")
async def update_request_status(request_id: str, status: str, note: str | None = None,
                                admin_id: str = AdminUser, db: DB = None):
    repo = ProjectRequestRepository(db)
    req = await repo.find_by_id(request_id)
    if not req: raise NotFoundError("Request")
    update: dict = {"status": status}
    if note: update["admin_note"] = note
    await repo.update(request_id, update)
    notif = NotificationService(db)
    await notif.notify_request_status(req["client_id"], req["project_title"], status)
    return {"success": True, "data": {"message": "Status updated."}}
