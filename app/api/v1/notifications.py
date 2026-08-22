from fastapi import APIRouter
from app.api.dependencies import DB, CurrentUser
from app.services.notification import NotificationService
from app.core.exceptions import NotFoundError

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(user_id: CurrentUser, db: DB):
    svc = NotificationService(db)
    items = await svc.list_for_user(user_id)
    for n in items: n["_id"] = str(n["_id"])
    unread = sum(1 for n in items if not n.get("read"))
    return {"success": True, "data": items, "unread_count": unread}


@router.patch("/{notif_id}/read")
async def mark_read(notif_id: str, user_id: CurrentUser, db: DB):
    svc = NotificationService(db)
    ok = await svc.mark_read(notif_id, user_id)
    if not ok: raise NotFoundError("Notification")
    return {"success": True, "data": {"message": "Marked as read."}}


@router.patch("/read-all")
async def mark_all_read(user_id: CurrentUser, db: DB):
    svc = NotificationService(db)
    count = await svc.mark_all_read(user_id)
    return {"success": True, "data": {"marked": count}}
