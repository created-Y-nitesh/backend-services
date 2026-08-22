# ==========================================================================
# AI ROUTES — Gemini-powered website assistant
# ==========================================================================
from __future__ import annotations
import logging
from typing import Optional
from fastapi import APIRouter, Cookie, Request
from pydantic import BaseModel

from app.api.dependencies import DB
from app.core.config import settings
from app.core.limiter import limiter
from app.core.security import COOKIE_ACCESS, decode_token
from app.services.ai.provider import get_ai_provider
from app.services.ai.prompts import SYSTEM_PROMPT_PUBLIC, SYSTEM_PROMPT_AUTHENTICATED
from app.services.ai.guardrails import apply_guardrails
from app.services.ai.tools import AITools

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ai", tags=["ai"])


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]


def _extract_user_id(token: Optional[str]) -> Optional[str]:
    if not token:
        return None
    try:
        payload = decode_token(token)
        return payload.get("sub")
    except Exception:
        return None


@router.post("/chat")
@limiter.limit(settings.RATE_LIMIT_AI)
async def chat(
    request: Request,
    body: ChatRequest,
    db: DB,
    access_token: Optional[str] = Cookie(default=None, alias=COOKIE_ACCESS),
):
    user_id = _extract_user_id(access_token)
    tools = AITools(db, current_user_id=user_id)

    system = SYSTEM_PROMPT_AUTHENTICATED if user_id else SYSTEM_PROMPT_PUBLIC

    # Build context block from tools
    context_parts: list[str] = []

    if user_id:
        try:
            requests = await tools.get_user_requests()
            projects = await tools.get_user_projects()
            notifs = await tools.get_user_notifications()
            if requests:
                context_parts.append(f"USER REQUESTS:\n{requests}")
            if projects:
                context_parts.append(f"USER PROJECTS:\n{projects}")
            if notifs:
                context_parts.append(f"UNREAD NOTIFICATIONS:\n{notifs}")
        except Exception as e:
            logger.warning("AI tool fetch failed: %s", e)

    # Always inject public context
    try:
        services = await tools.get_public_services()
        portfolio = await tools.get_public_projects()
        faqs = await tools.get_public_faqs()
        context_parts.append(f"SERVICES:\n{services}")
        if portfolio:
            context_parts.append(f"PORTFOLIO:\n{portfolio}")
        context_parts.append(f"FAQS:\n{faqs}")
    except Exception as e:
        logger.warning("AI public context fetch failed: %s", e)

    if context_parts:
        system += "\n\n--- CURRENT DATA ---\n" + "\n\n".join(context_parts)

    messages = [{"role": m.role, "content": m.content} for m in body.messages]
    messages = apply_guardrails(messages)

    try:
        provider = get_ai_provider()
        reply = await provider.chat(messages, system=system)
    except Exception as e:
        logger.error("Gemini chat error: %s", e)
        reply = "I'm having trouble connecting right now. Please try again shortly."

    return {"success": True, "data": {"reply": reply}}
