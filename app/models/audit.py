from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional, Any
from pydantic import BaseModel, Field


class AuditLog(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    admin_id: str
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    metadata: dict[str, Any] = {}
    ip_hash: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))

    model_config = {"populate_by_name": True}
