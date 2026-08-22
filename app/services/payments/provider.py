from __future__ import annotations
import hmac, hashlib
import logging
import httpx
from app.core.config import settings
from app.services.payments.base import BasePaymentProvider

logger = logging.getLogger(__name__)


class RazorpayProvider(BasePaymentProvider):
    BASE = "https://api.razorpay.com/v1"

    def __init__(self):
        self.key_id = settings.PAYMENT_PUBLIC_KEY
        self.key_secret = settings.PAYMENT_SECRET_KEY
        self.webhook_secret = settings.PAYMENT_WEBHOOK_SECRET

    def _auth(self): return (self.key_id, self.key_secret)

    async def create_order(self, amount: float, currency: str,
                           idempotency_key: str, metadata: dict = {}) -> dict:
        payload = {
            "amount": int(amount * 100),  # paise
            "currency": currency,
            "receipt": idempotency_key,
            "notes": metadata,
        }
        async with httpx.AsyncClient(auth=self._auth(), timeout=15) as c:
            r = await c.post(f"{self.BASE}/orders", json=payload)
            r.raise_for_status()
            return r.json()

    async def verify_payment(self, payment_id: str, order_id: str, signature: str) -> bool:
        body = f"{order_id}|{payment_id}"
        expected = hmac.new(
            self.key_secret.encode(), body.encode(), hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    async def get_payment(self, payment_id: str) -> dict:
        async with httpx.AsyncClient(auth=self._auth(), timeout=15) as c:
            r = await c.get(f"{self.BASE}/payments/{payment_id}")
            r.raise_for_status()
            return r.json()

    async def refund(self, payment_id: str, amount: float) -> dict:
        async with httpx.AsyncClient(auth=self._auth(), timeout=15) as c:
            r = await c.post(f"{self.BASE}/payments/{payment_id}/refund", json={"amount": int(amount * 100)})
            r.raise_for_status()
            return r.json()

    def verify_webhook_signature(self, payload: bytes, signature: str) -> bool:
        expected = hmac.new(
            self.webhook_secret.encode(), payload, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature)


def get_payment_provider() -> BasePaymentProvider:
    provider = settings.PAYMENT_PROVIDER.lower()
    if provider == "razorpay":
        return RazorpayProvider()
    raise ValueError(f"Unsupported payment provider: {provider}")
