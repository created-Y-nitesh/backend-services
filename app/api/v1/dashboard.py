from __future__ import annotations
from fastapi import APIRouter
from app.api.dependencies import DB, CurrentUser
from app.repositories.projects import ClientProjectRepository, ProjectRequestRepository
from app.services.notification import NotificationService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("")
async def client_dashboard(user_id: CurrentUser, db: DB):
    proj_repo = ClientProjectRepository(db)
    req_repo = ProjectRequestRepository(db)
    notif_svc = NotificationService(db)

    active = await proj_repo.find_by_client(user_id, limit=5)
    requests = await req_repo.find_by_client(user_id, limit=5)
    notifications = await notif_svc.list_for_user(user_id, unread_only=False)

    completed_count = sum(1 for p in active if p.get("status") == "COMPLETED")
    pending_req = sum(1 for r in requests if r.get("status") in ("NEW", "REVIEWING"))

    for p in active: p["_id"] = str(p["_id"])
    for r in requests:
        r.pop("admin_note", None)
        r["_id"] = str(r["_id"])
    for n in notifications: n["_id"] = str(n["_id"])

    user = await db["users"].find_one({"_id": __import__("bson").ObjectId(user_id)})
    user_data = {}
    if user:
        user_data = {"name": user.get("name"), "email": user.get("email"),
                     "avatar_url": user.get("avatar_url"), "is_verified": user.get("is_verified")}

    return {"success": True, "data": {
        "user": user_data,
        "active_projects": active,
        "pending_requests": pending_req,
        "completed_projects": completed_count,
        "recent_requests": requests[:3],
        "recent_notifications": notifications[:5],
    }}
