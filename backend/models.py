"""SQLAlchemy ORM models for Dev Scroll."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Repository(Base):
    """Cached GitHub repository metadata and English-translated README content."""

    __tablename__ = "repositories"
    __table_args__ = (
        UniqueConstraint("github_id", name="uq_repositories_github_id"),
        UniqueConstraint("full_name", name="uq_repositories_full_name"),
        Index("ix_repositories_language_stars", "language", "stars"),
        Index("ix_repositories_trending_score", "trending_score"),
        Index("ix_repositories_updated_at_gh", "updated_at_gh"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    github_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    owner_login: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    owner_avatar_url: Mapped[str] = mapped_column(String(500), default="")
    owner_html_url: Mapped[str] = mapped_column(String(500), default="")
    owner_type: Mapped[str] = mapped_column(String(50), default="User")

    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    translated_from: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    stars: Mapped[int] = mapped_column(Integer, default=0, index=True)
    forks: Mapped[int] = mapped_column(Integer, default=0)
    watchers: Mapped[int] = mapped_column(Integer, default=0)
    open_issues: Mapped[int] = mapped_column(Integer, default=0)
    language: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)

    languages_json: Mapped[str] = mapped_column(Text, default="{}")
    topics_json: Mapped[str] = mapped_column(Text, default="[]")
    contributors_json: Mapped[str] = mapped_column(Text, default="[]")
    contributors_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    html_url: Mapped[str] = mapped_column(String(500), nullable=False)
    homepage: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    license_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    default_branch: Mapped[str] = mapped_column(String(100), default="main")

    created_at_gh: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    updated_at_gh: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    pushed_at_gh: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    readme_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    trending_score: Mapped[float] = mapped_column(Float, default=0.0)
    last_fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    summary: Mapped[Optional["AISummary"]] = relationship(
        "AISummary",
        back_populates="repository",
        uselist=False,
        cascade="all, delete-orphan",
    )

    @property
    def topics(self) -> list[str]:
        try:
            data = json.loads(self.topics_json or "[]")
            return data if isinstance(data, list) else []
        except Exception:
            return []

    @property
    def languages(self) -> dict[str, int]:
        try:
            data = json.loads(self.languages_json or "{}")
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    @property
    def contributors(self) -> list[dict[str, Any]]:
        try:
            data = json.loads(self.contributors_json or "[]")
            return data if isinstance(data, list) else []
        except Exception:
            return []


class AISummary(Base):
    """English structured visual summary for a repository."""

    __tablename__ = "ai_summaries"
    __table_args__ = (
        UniqueConstraint("repository_id", name="uq_ai_summaries_repository_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    project_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    what_is_it: Mapped[str] = mapped_column(Text, nullable=False)
    problem_solved: Mapped[str] = mapped_column(Text, nullable=False)
    what_it_does: Mapped[str] = mapped_column(Text, nullable=False)
    main_features_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    target_audience: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty_level: Mapped[str] = mapped_column(
        String(32), default="Intermediate", nullable=False
    )
    technologies_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    source_type: Mapped[str] = mapped_column(
        String(32), default="fallback", nullable=False
    )
    model_used: Mapped[str] = mapped_column(
        String(80), default="metadata-analyzer", nullable=False
    )
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    repository: Mapped["Repository"] = relationship(
        "Repository", back_populates="summary"
    )

    @property
    def main_features(self) -> list[str]:
        try:
            data = json.loads(self.main_features_json or "[]")
            return data if isinstance(data, list) else []
        except Exception:
            return []

    @property
    def technologies(self) -> list[str]:
        try:
            data = json.loads(self.technologies_json or "[]")
            return data if isinstance(data, list) else []
        except Exception:
            return []


class APICache(Base):
    """Persistent key-value JSON cache with expiration timestamps for API & translation responses."""

    __tablename__ = "api_cache"
    __table_args__ = (
        UniqueConstraint("cache_key", name="uq_api_cache_key"),
        Index("ix_api_cache_expires_at", "expires_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cache_key: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    response_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
