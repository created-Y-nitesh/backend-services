from fastapi import APIRouter
from app.api.v1 import auth, public, requests, dashboard, notifications, contact, messages, payments, ai
from app.api.v1.admin import dashboard as admin_dashboard, users, projects as admin_projects, sync as admin_sync
from app.api.v1.admin import certifications, settings as admin_settings

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router)
api_router.include_router(public.router)
api_router.include_router(requests.router)
api_router.include_router(dashboard.router)
api_router.include_router(notifications.router)
api_router.include_router(contact.router)
api_router.include_router(messages.router)
api_router.include_router(payments.router)
api_router.include_router(ai.router)
api_router.include_router(admin_dashboard.router)
api_router.include_router(users.router)
api_router.include_router(admin_projects.router)
api_router.include_router(certifications.router)
api_router.include_router(admin_sync.router)
api_router.include_router(admin_settings.router)
