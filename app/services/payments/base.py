from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Any


class BasePaymentProvider(ABC):
    @abstractmethod
    async def create_order(self, amount: float, currency: str,
                           idempotency_key: str, metadata: dict = {}) -> dict:
        ...

    @abstractmethod
    async def verify_payment(self, payment_id: str, order_id: str, signature: str) -> bool:
        ...

    @abstractmethod
    async def get_payment(self, payment_id: str) -> dict:
        ...

    @abstractmethod
    async def refund(self, payment_id: str, amount: float) -> dict:
        ...

    @abstractmethod
    def verify_webhook_signature(self, payload: bytes, signature: str) -> bool:
        ...
