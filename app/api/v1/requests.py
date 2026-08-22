# ==========================================================================
# PROJECT REQUESTS — requires authentication
# ==========================================================================
from __future__ import annotations
from datetime import datetime, timezone
from fastapi import APIRouter
from app.api.dependencies import DB, CurrentUser
from app.repositories.projects import ProjectRequestRepository
from app.schemas.project import ProjectRequestCreate, ProjectRequestUpdate
from app.core.exceptions import NotFoundError, ForbiddenError
from app.services.notification import NotificationService

router = APIRouter(prefix="/requests", tags=["requests"])


@router.post("", status_code=201)
async def create_request(body: ProjectRequestCreate, user_id: CurrentUser, db: DB):
    repo = ProjectRequestRepository(db)
    user = await db["users"].find_one({"_id": __import__("bson").ObjectId(user_id)})
    if not user:
        raise NotFoundError("User")

    client_name = user.get("name", "Client")
    client_email = user.get("email", "")
    client_telegram = user.get("telegram_username", "") or ""

    data = body.model_dump()
    data.update({
        "client_id": user_id,
        "client_name": client_name,
        "client_email": client_email,
        "client_telegram": client_telegram,
        "status": "NEW",
        "created_at": datetime.now(tz=timezone.utc),
        "updated_at": datetime.now(tz=timezone.utc),
    })
    rid = await repo.create(data)

    # Telegram + in-app admin notification
    notif = NotificationService(db)
    await notif.notify_new_request(
        client_name=client_name,
        client_email=client_email,
        client_telegram=f"@{client_telegram}" if client_telegram else "",
        service=body.service_type,
        project_title=body.project_title,
        budget=body.budget_range,
        timeline=body.timeline,
        request_id=rid,
    )
    return {"success": True, "data": {"request_id": rid}}


@router.get("")
async def list_requests(user_id: CurrentUser, db: DB, page: int = 1, limit: int = 10):
    repo = ProjectRequestRepository(db)
    skip = (page - 1) * limit
    requests = await repo.find_by_client(user_id, skip=skip, limit=limit)
    for r in requests:
        r.pop("admin_note", None)
        r["_id"] = str(r["_id"])
    return {"success": True, "data": requests, "pagination": {"page": page, "limit": limit}}


@router.get("/{request_id}")
async def get_request(request_id: str, user_id: CurrentUser, db: DB):
    repo = ProjectRequestRepository(db)
    req = await repo.find_by_id(request_id)
    if not req:
        raise NotFoundError("Request")
    if req["client_id"] != user_id:
        raise ForbiddenError()
    req.pop("admin_note", None)
    req["_id"] = str(req["_id"])
    return {"success": True, "data": req}


@router.put("/{request_id}")
async def update_request(request_id: str, body: ProjectRequestUpdate, user_id: CurrentUser, db: DB):
    repo = ProjectRequestRepository(db)
    req = await repo.find_by_id(request_id)
    if not req:
        raise NotFoundError("Request")
    if req["client_id"] != user_id:
        raise ForbiddenError()
    if req["status"] not in ("NEW",):
        from app.core.exceptions import ValidationError
        raise ValidationError("Cannot update request in current status.")
    update_data = {k: v for k, v in body.model_dump().items() if v is not None}
    await repo.update(request_id, update_data)
    return {"success": True, "data": {"message": "Request updated."}}
