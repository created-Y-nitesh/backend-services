from __future__ import annotations
from datetime import datetime, timezone
from fastapi import APIRouter
from pydantic import BaseModel
from app.api.dependencies import DB, CurrentUser
from app.repositories.messages import MessageRepository
from app.repositories.projects import ClientProjectRepository
from app.core.exceptions import NotFoundError, ForbiddenError
from app.models.notification import NotificationType
from app.services.notification import NotificationService

router = APIRouter(prefix="/projects", tags=["messages"])


class MessageCreate(BaseModel):
    content: str
    attachments: list[str] = []


@router.get("/{project_id}/messages")
async def list_messages(project_id: str, user_id: CurrentUser, db: DB, page: int = 1):
    proj_repo = ClientProjectRepository(db)
    proj = await proj_repo.find_by_id(project_id)
    if not proj: raise NotFoundError("Project")
    if proj["client_id"] != user_id:
        raise ForbiddenError()
    msg_repo = MessageRepository(db)
    skip = (page - 1) * 50
    msgs = await msg_repo.find_by_project(project_id, skip=skip)
    for m in msgs: m["_id"] = str(m["_id"])
    return {"success": True, "data": msgs}


@router.post("/{project_id}/messages", status_code=201)
async def send_message(project_id: str, body: MessageCreate, user_id: CurrentUser, db: DB):
    proj_repo = ClientProjectRepository(db)
    proj = await proj_repo.find_by_id(project_id)
    if not proj: raise NotFoundError("Project")
    if proj["client_id"] != user_id:
        raise ForbiddenError()
    msg_repo = MessageRepository(db)
    doc = {
        "project_id": project_id,
        "sender_id": user_id,
        "receiver_id": proj.get("assigned_admin"),
        "content": body.content,
        "attachments": body.attachments,
        "created_at": datetime.now(tz=timezone.utc),
        "read_at": None,
    }
    mid = await msg_repo.create(doc)
    # Notify admin
    admin = await db["users"].find_one({"role": "ADMIN"})
    if admin:
        notif = NotificationService(db)
        await notif.create(str(admin["_id"]), NotificationType.MESSAGE,
                           "New Message", f"New message on project: {proj.get('title')}")
    return {"success": True, "data": {"message_id": mid}}
