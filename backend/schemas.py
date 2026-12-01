"""Pydantic schemas for Dev Scroll API responses."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class OwnerSchema(BaseModel):
    login: str
    avatar_url: str = ""
    html_url: str = ""
    type: str = "User"


class ContributorSchema(BaseModel):
    login: str
    avatar_url: str = ""
    html_url: str = ""
    contributions: int = 0


class SummarySchema(BaseModel):
    project_explanation: str
    what_is_it: str
    problem_solved: str
    what_it_does: str
    main_features: list[str] = Field(default_factory=list)
    target_audience: str
    difficulty_level: str = "Intermediate"
    technologies: list[str] = Field(default_factory=list)
    source_type: str = "fallback"
    model_used: str = "metadata-analyzer"
    translated_from: Optional[str] = None
    is_verified: bool = False
    disclaimer: str = (
        "Generated automatically from repository README and metadata. "
        "Always check the official GitHub repository for verified details."
    )
    generated_at: Optional[datetime] = None


class RepositoryCardSchema(BaseModel):
    id: int
    github_id: int
    full_name: str
    name: str
    owner: OwnerSchema
    description: Optional[str] = None
    translated_from: Optional[str] = None
    stars: int = 0
    forks: int = 0
    watchers: int = 0
    open_issues: int = 0
    language: Optional[str] = None
    languages: dict[str, int] = Field(default_factory=dict)
    topics: list[str] = Field(default_factory=list)
    contributors: list[ContributorSchema] = Field(default_factory=list)
    contributors_count: Optional[int] = None
    html_url: str
    homepage: Optional[str] = None
    license_name: Optional[str] = None
    default_branch: str = "main"
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    pushed_at: Optional[str] = None
    trending_score: float = 0.0
    trending_reason: Optional[str] = None
    summary: Optional[SummarySchema] = None


class RepositoryDetailSchema(RepositoryCardSchema):
    readme_content: Optional[str] = None
    last_fetched_at: Optional[datetime] = None


class PaginatedRepositoriesResponse(BaseModel):
    items: list[RepositoryCardSchema]
    page: int
    per_page: int
    total_count: int
    has_more: bool
    rate_limit: dict[str, Any] = Field(default_factory=dict)
    from_cache: bool = False
    notice: Optional[str] = None
