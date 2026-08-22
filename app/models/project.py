# ==========================================================================
# PROJECT MODELS — Portfolio + Client projects + Milestones
# ==========================================================================
from __future__ import annotations
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, Field


class ProjectStatus(str, Enum):
    DRAFT = "DRAFT"; PUBLISHED = "PUBLISHED"; ARCHIVED = "ARCHIVED"

class ClientProjectStatus(str, Enum):
    WAITING = "WAITING"; PLANNING = "PLANNING"; DESIGN = "DESIGN"
    DEVELOPMENT = "DEVELOPMENT"; TESTING = "TESTING"; REVIEW = "REVIEW"
    DEPLOYMENT = "DEPLOYMENT"; COMPLETED = "COMPLETED"
    ON_HOLD = "ON_HOLD"; CANCELLED = "CANCELLED"

class MilestoneStatus(str, Enum):
    PENDING = "PENDING"; IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"; BLOCKED = "BLOCKED"

class RequestStatus(str, Enum):
    NEW = "NEW"; REVIEWING = "REVIEWING"; DISCUSSION = "DISCUSSION"
    QUOTED = "QUOTED"; APPROVED = "APPROVED"; REJECTED = "REJECTED"; CANCELLED = "CANCELLED"


class Milestone(BaseModel):
    id: str = Field(default_factory=lambda: str(__import__('uuid').uuid4()))
    title: str
    description: Optional[str] = None
    amount: float = 0.0
    status: MilestoneStatus = MilestoneStatus.PENDING
    due_date: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class PortfolioProject(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    title: str
    slug: str
    description: str
    short_description: str
    category: str
    technologies: List[str] = []
    thumbnail_url: Optional[str] = None
    gallery: List[str] = []
    github_url: Optional[str] = None
    live_url: Optional[str] = None
    featured: bool = False
    status: ProjectStatus = ProjectStatus.DRAFT
    year: int = 2024
    display_order: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))

    model_config = {"populate_by_name": True}

    @classmethod
    def from_mongo(cls, doc: dict) -> "PortfolioProject":
        if doc and "_id" in doc:
            doc["_id"] = str(doc["_id"])
        return cls(**doc)


class ProjectRequest(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    client_id: str
    service_type: str
    project_title: str
    description: str
    budget_range: str
    timeline: str
    requirements: Optional[str] = None
    reference_links: List[str] = []
    attachments: List[str] = []
    status: RequestStatus = RequestStatus.NEW
    admin_note: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))

    model_config = {"populate_by_name": True}

    @classmethod
    def from_mongo(cls, doc: dict) -> "ProjectRequest":
        if doc and "_id" in doc:
            doc["_id"] = str(doc["_id"])
        return cls(**doc)


class ClientProject(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    request_id: str
    client_id: str
    title: str
    description: str
    service: str
    status: ClientProjectStatus = ClientProjectStatus.WAITING
    progress: int = 0
    start_date: Optional[datetime] = None
    expected_completion: Optional[datetime] = None
    amount: float = 0.0
    currency: str = "INR"
    milestones: List[Milestone] = []
    assigned_admin: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))

    model_config = {"populate_by_name": True}

    @classmethod
    def from_mongo(cls, doc: dict) -> "ClientProject":
        if doc and "_id" in doc:
            doc["_id"] = str(doc["_id"])
        return cls(**doc)
