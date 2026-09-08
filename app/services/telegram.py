# ==========================================================================
# TELEGRAM SERVICE — Admin notifications
# ==========================================================================
from __future__ import annotations
import html
import logging
import asyncio
from datetime import datetime, timezone

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"


def escape_telegram_html(text: str) -> str:
    """Escape user-controlled values for safe Telegram HTML."""
    return html.escape(str(text or ""), quote=False)


def _admin_console_url() -> str:
    """Base URL of the admin console.

    The console is deployed to its own host (ADMIN_URL), not under the
    public site any more, so these alert links must not be built from
    FRONTEND_URL. Falls back to FRONTEND_URL only when ADMIN_URL is unset,
    which keeps a single-host development setup working.
    """
    return (settings.ADMIN_URL or settings.FRONTEND_URL).rstrip("/")


class TelegramService:
    def __init__(self):
        self.token = settings.TELEGRAM_BOT_TOKEN
        self.chat_id = settings.TELEGRAM_ADMIN_CHAT_ID

    def _enabled(self) -> bool:
        return bool(self.token and self.chat_id)

    async def send(self, text: str, parse_mode: str = "HTML") -> bool:
        if not self._enabled():
            logger.debug("Telegram not configured, skipping.")
            return False
        url = TELEGRAM_API.format(token=self.token)
        payload = {"chat_id": self.chat_id, "text": text, "parse_mode": parse_mode,
                   "disable_web_page_preview": False}
        for attempt in range(3):
            try:
                async with httpx.AsyncClient(timeout=10) as client:
                    r = await client.post(url, json=payload)
                    r.raise_for_status()
                    return True
            except Exception as e:
                logger.warning("Telegram attempt %d failed: %s", attempt + 1, e)
                if attempt < 2:
                    await asyncio.sleep(2 ** attempt)
        return False

    async def send_new_request_alert(
        self,
        client_name: str,
        client_email: str,
        client_telegram: str,
        service: str,
        project_title: str,
        budget: str,
        timeline: str,
        request_id: str,
    ) -> bool:
        name_safe = escape_telegram_html(client_name)
        email_safe = escape_telegram_html(client_email)
        tg_safe = escape_telegram_html(client_telegram or "—")
        svc_safe = escape_telegram_html(service)
        title_safe = escape_telegram_html(project_title)
        budget_safe = escape_telegram_html(budget)
        timeline_safe = escape_telegram_html(timeline)
        request_safe = escape_telegram_html(request_id)
        # The console is a single-page, tabbed app — it has no per-request
        # route to deep-link into, so link to the console itself and carry
        # the id in the message so it can be matched in the Requests tab.
        view_url = f"{_admin_console_url()}/index.html"

        msg = (
            "━━━━━━━━━━━━━━━━━━━━\n"
            "🆕 <b>NEW PROJECT REQUEST</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👤 <b>Client</b>\n{name_safe}\n\n"
            f"📧 <b>Email</b>\n{email_safe}\n\n"
            f"📱 <b>Telegram</b>\n{tg_safe}\n\n"
            f"🛠 <b>Service</b>\n{svc_safe}\n\n"
            f"📦 <b>Project</b>\n{title_safe}\n\n"
            f"💰 <b>Budget</b>\n{budget_safe}\n\n"
            f"⏱ <b>Timeline</b>\n{timeline_safe}\n\n"
            f"🆔 <b>Request</b>\n<code>{request_safe}</code>\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f'🔗 <a href="{view_url}">Open Admin Console → Requests</a>'
        )
        return await self.send(msg)

    async def send_payment_alert(
        self,
        client_name: str,
        client_email: str,
        client_telegram: str,
        project_title: str,
        service: str,
        amount: float,
        currency: str,
        order_id: str,
        payment_id: str,
        project_id: str,
    ) -> bool:
        name_safe = escape_telegram_html(client_name)
        email_safe = escape_telegram_html(client_email)
        tg_safe = escape_telegram_html(client_telegram or "—")
        title_safe = escape_telegram_html(project_title)
        svc_safe = escape_telegram_html(service)
        order_safe = escape_telegram_html(order_id)
        pay_safe = escape_telegram_html(payment_id)
        amt_str = f"₹{amount:,.2f}" if currency.upper() == "INR" else f"{currency} {amount:,.2f}"
        now_ist = datetime.now(tz=timezone.utc).strftime("%d %b %Y, %H:%M UTC")
        # See _admin_console_url(): the console has no per-project route, so
        # this links to the console root rather than a 404 on the public site.
        view_url = f"{_admin_console_url()}/index.html"

        msg = (
            "━━━━━━━━━━━━━━━━━━━━\n"
            "💳 <b>PAYMENT RECEIVED</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👤 <b>Client</b>\n{name_safe}\n\n"
            f"📧 <b>Email</b>\n{email_safe}\n\n"
            f"📱 <b>Telegram</b>\n{tg_safe}\n\n"
            f"📦 <b>Project</b>\n{title_safe}\n\n"
            f"🛠 <b>Service</b>\n{svc_safe}\n\n"
            f"💰 <b>Amount</b>\n{amt_str}\n\n"
            "✅ <b>Status</b>\nSUCCESS\n\n"
            f"🧾 <b>Order</b>\n<code>{order_safe}</code>\n\n"
            f"🔑 <b>Payment</b>\n<code>{pay_safe}</code>\n\n"
            f"🕒 {now_ist}\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f'🔗 <a href="{view_url}">Open Admin Console → Payments</a>'
        )
        return await self.send(msg)

    async def send_system_alert(self, title: str, body: str) -> bool:
        msg = f"⚠️ <b>{escape_telegram_html(title)}</b>\n\n{escape_telegram_html(body)}"
        return await self.send(msg)
