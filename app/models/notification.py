from __future__ import annotations
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Any
from pydantic import BaseModel, Field


class NotificationType(str, Enum):
    PROJECT_REQUEST = "PROJECT_REQUEST"; PROJECT_STATUS = "PROJECT_STATUS"
    MESSAGE = "MESSAGE"; PAYMENT = "PAYMENT"; SYSTEM = "SYSTEM"; WELCOME = "WELCOME"


class Notification(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    user_id: str
    type: NotificationType
    title: str
    message: str
    read: bool = False
    metadata: dict[str, Any] = {}
    created_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))

    model_config = {"populate_by_name": True}

    @classmethod
    def from_mongo(cls, doc: dict) -> "Notification":
        if doc and "_id" in doc:
            doc["_id"] = str(doc["_id"])
        return cls(**doc)
