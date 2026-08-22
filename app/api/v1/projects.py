# ==========================================================================
# CLIENT PROJECTS — the authenticated client's own active/completed projects
# (distinct from admin/projects.py which manages all clients' projects).
# ==========================================================================
from __future__ import annotations
from fastapi import APIRouter
from app.api.dependencies import DB, CurrentUser
from app.repositories.projects import ClientProjectRepository
from app.core.exceptions import NotFoundError, ForbiddenError

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("/mine")
async def list_my_projects(user_id: CurrentUser, db: DB, page: int = 1, limit: int = 20):
    repo = ClientProjectRepository(db)
    skip = (page - 1) * limit
    projects = await repo.find_by_client(user_id, skip=skip, limit=limit)
    for p in projects:
        p["_id"] = str(p["_id"])
    return {"success": True, "data": projects}


@router.get("/mine/{project_id}")
async def get_my_project(project_id: str, user_id: CurrentUser, db: DB):
    repo = ClientProjectRepository(db)
    proj = await repo.find_by_id(project_id)
    if not proj:
        raise NotFoundError("Project")
    if proj["client_id"] != user_id:
        raise ForbiddenError()
    proj["_id"] = str(proj["_id"])
    return {"success": True, "data": proj}
