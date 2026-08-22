# ==========================================================================
# AI TOOLS — Controlled backend data access for Gemini
# Never gives AI direct MongoDB access; uses safe wrapper functions.
# ==========================================================================
from __future__ import annotations
import logging
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)


class AITools:
    def __init__(self, db: AsyncIOMotorDatabase, current_user_id: Optional[str] = None):
        self.db = db
        self.user_id = current_user_id

    async def get_public_projects(self) -> list[dict]:
        cursor = self.db["portfolio_projects"].find(
            {"status": "PUBLISHED"},
            {"_id": 1, "title": 1, "description": 1, "tech_stack": 1,
             "category": 1, "demo_url": 1, "image_url": 1}
        ).sort("display_order", 1).limit(20)
        projects = await cursor.to_list(20)
        for p in projects:
            p["_id"] = str(p["_id"])
        return projects

    async def get_public_services(self) -> list[dict]:
        """Return static service list (no DB needed)."""
        return [
            {"name": "Website Development", "description": "Custom websites — portfolios, landing pages, business sites"},
            {"name": "Web App / SaaS", "description": "Full-stack web applications and SaaS platforms"},
            {"name": "Telegram Bot", "description": "Custom Telegram bots for automation, notifications, commerce"},
            {"name": "Discord Bot", "description": "Feature-rich Discord bots for communities and servers"},
            {"name": "AI Tool", "description": "AI-powered tools and integrations using modern LLMs"},
            {"name": "API Development", "description": "RESTful APIs and backend services"},
            {"name": "Automation", "description": "Workflow automation, integrations, and scripting"},
        ]

    async def get_public_faqs(self) -> list[dict]:
        return [
            {"q": "How do I hire Nitesh?", "a": "Create an account and submit a project request through the website."},
            {"q": "How long does a project take?", "a": "Depends on scope. Simple bots: 1-2 weeks. Full SaaS: 4-12 weeks."},
            {"q": "What's the payment process?", "a": "A quote is provided after reviewing your request. Payment is via Razorpay (INR)."},
            {"q": "Do you do maintenance?", "a": "Yes, post-launch support and maintenance is available."},
            {"q": "What technologies do you use?", "a": "FastAPI, Python, JavaScript, MongoDB, React, Node.js, Telegram Bot API, and more."},
        ]

    async def get_user_requests(self) -> list[dict]:
        if not self.user_id:
            return []
        from app.repositories.projects import ProjectRequestRepository
        repo = ProjectRequestRepository(self.db)
        requests = await repo.find_by_client(self.user_id, skip=0, limit=10)
        result = []
        for r in requests:
            result.append({
                "id": str(r["_id"]),
                "title": r.get("project_title", "Untitled"),
                "service": r.get("service_type", ""),
                "status": r.get("status", ""),
                "created_at": str(r.get("created_at", "")),
            })
        return result

    async def get_user_projects(self) -> list[dict]:
        if not self.user_id:
            return []
        from bson import ObjectId
        try:
            cursor = self.db["client_projects"].find(
                {"client_id": self.user_id},
                {"_id": 1, "title": 1, "status": 1, "progress": 1,
                 "amount": 1, "currency": 1, "service_type": 1}
            ).sort("created_at", -1).limit(10)
            projects = await cursor.to_list(10)
            for p in projects:
                p["_id"] = str(p["_id"])
            return projects
        except Exception as e:
            logger.error("get_user_projects error: %s", e)
            return []

    async def get_user_notifications(self) -> list[dict]:
        if not self.user_id:
            return []
        cursor = self.db["notifications"].find(
            {"user_id": self.user_id, "read": False},
            {"_id": 1, "title": 1, "message": 1, "created_at": 1}
        ).sort("created_at", -1).limit(5)
        notifs = await cursor.to_list(5)
        for n in notifs:
            n["_id"] = str(n["_id"])
        return notifs
