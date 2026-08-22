from fastapi import APIRouter
from app.api.dependencies import DB, AdminUser
from app.repositories.users import UserRepository
from app.repositories.projects import PortfolioProjectRepository, ClientProjectRepository, ProjectRequestRepository
from app.repositories.payments import PaymentRepository

router = APIRouter(prefix="/admin/dashboard", tags=["admin"])


@router.get("")
async def admin_dashboard(admin_id: AdminUser, db: DB):
    user_repo = UserRepository(db)
    proj_repo = ClientProjectRepository(db)
    req_repo = ProjectRequestRepository(db)
    pay_repo = PaymentRepository(db)

    total_users = await user_repo.count(role="CLIENT")
    new_requests = await req_repo.count(status="NEW")
    active_projects = await proj_repo.count(status="DEVELOPMENT") + await proj_repo.count(status="DESIGN")
    completed = await proj_repo.count(status="COMPLETED")
    pending_payments = await pay_repo.count(status="PENDING")
    revenue = await pay_repo.sum_successful()

    recent_requests = await req_repo.list_all(limit=5)
    recent_payments = await pay_repo.list_all(limit=5)

    for r in recent_requests: r["_id"] = str(r["_id"])
    for p in recent_payments: p["_id"] = str(p["_id"])

    return {"success": True, "data": {
        "total_users": total_users,
        "new_requests": new_requests,
        "active_projects": active_projects,
        "completed_projects": completed,
        "pending_payments": pending_payments,
        "revenue_inr": revenue,
        "recent_requests": recent_requests,
        "recent_payments": recent_payments,
    }}
