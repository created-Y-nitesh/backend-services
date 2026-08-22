from fastapi import APIRouter, Query
from app.api.dependencies import DB, AdminUser
from app.repositories.users import UserRepository
from app.core.exceptions import NotFoundError

router = APIRouter(prefix="/admin/users", tags=["admin"])


@router.get("")
async def list_users(admin_id: AdminUser, db: DB, page: int = 1, limit: int = 20, role: str | None = None):
    repo = UserRepository(db)
    skip = (page - 1) * limit
    users = await repo.list_all(skip=skip, limit=limit, role=role)
    total = await repo.count(role=role)
    for u in users:
        u["_id"] = str(u["_id"])
        u.pop("password_hash", None)
    return {"success": True, "data": users, "pagination": {"page": page, "limit": limit, "total": total}}


@router.get("/{user_id}")
async def get_user(user_id: str, admin_id: AdminUser, db: DB):
    repo = UserRepository(db)
    user = await repo.find_by_id(user_id)
    if not user: raise NotFoundError("User")
    user["_id"] = str(user["_id"])
    user.pop("password_hash", None)
    return {"success": True, "data": user}


@router.patch("/{user_id}/status")
async def toggle_user_status(user_id: str, admin_id: AdminUser, db: DB):
    repo = UserRepository(db)
    user = await repo.find_by_id(user_id)
    if not user: raise NotFoundError("User")
    new_status = not user.get("is_active", True)
    await repo.update(user_id, {"is_active": new_status})
    return {"success": True, "data": {"is_active": new_status}}
