from __future__ import annotations
from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class PaymentStatus(str, Enum):
    CREATED = "CREATED"; PENDING = "PENDING"; SUCCESS = "SUCCESS"
    FAILED = "FAILED"; REFUNDED = "REFUNDED"; CANCELLED = "CANCELLED"

class QuoteStatus(str, Enum):
    DRAFT = "DRAFT"; SENT = "SENT"; ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"; EXPIRED = "EXPIRED"

class InvoiceStatus(str, Enum):
    DRAFT = "DRAFT"; SENT = "SENT"; PAID = "PAID"
    OVERDUE = "OVERDUE"; CANCELLED = "CANCELLED"


class Payment(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    provider: str
    client_id: str
    project_id: str
    amount: float
    currency: str = "INR"
    status: PaymentStatus = PaymentStatus.CREATED
    provider_reference: Optional[str] = None
    order_reference: Optional[str] = None
    idempotency_key: Optional[str] = None
    metadata: dict = {}
    created_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))

    model_config = {"populate_by_name": True}

    @classmethod
    def from_mongo(cls, doc: dict) -> "Payment":
        if doc and "_id" in doc:
            doc["_id"] = str(doc["_id"])
        return cls(**doc)


class QuoteItem(BaseModel):
    description: str
    quantity: float = 1
    unit_price: float
    total: float

class Quote(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    request_id: str
    client_id: str
    items: list[QuoteItem] = []
    subtotal: float = 0.0
    discount: float = 0.0
    tax: float = 0.0
    total: float = 0.0
    currency: str = "INR"
    valid_until: Optional[datetime] = None
    notes: Optional[str] = None
    status: QuoteStatus = QuoteStatus.DRAFT
    created_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))

    model_config = {"populate_by_name": True}

    @classmethod
    def from_mongo(cls, doc: dict) -> "Quote":
        if doc and "_id" in doc:
            doc["_id"] = str(doc["_id"])
        return cls(**doc)
