from __future__ import annotations
from typing import Optional
from pydantic import BaseModel


class ProjectRequestCreate(BaseModel):
    project_title: str
    service_type: str
    description: str
    budget_range: str
    timeline: str
    telegram: Optional[str] = None
    company: Optional[str] = None


class ProjectRequestUpdate(BaseModel):
    project_title: Optional[str] = None
    service_type: Optional[str] = None
    description: Optional[str] = None
    budget_range: Optional[str] = None
    timeline: Optional[str] = None


class PortfolioProjectCreate(BaseModel):
    title: str
    slug: Optional[str] = None
    description: str = ""
    short_description: str = ""
    tech_stack: list[str] = []
    category: str = ""
    image_url: str = ""
    thumbnail_url: str = ""
    gallery: list[str] = []
    demo_url: str = ""
    repo_url: str = ""
    client: str = ""
    display_order: int = 0
    featured: bool = False


class PortfolioProjectUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    short_description: Optional[str] = None
    tech_stack: Optional[list[str]] = None
    category: Optional[str] = None
    image_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    gallery: Optional[list[str]] = None
    demo_url: Optional[str] = None
    repo_url: Optional[str] = None
    client: Optional[str] = None
    status: Optional[str] = None
    display_order: Optional[int] = None
    featured: Optional[bool] = None
