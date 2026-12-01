"""Helper serializers converting SQLAlchemy ORM objects to Pydantic response schemas."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from backend.ai_service import ensure_instant_summary
from backend.github_service import compute_trending_metrics
from backend.models import AISummary, Repository
from backend.schemas import (
    ContributorSchema,
    OwnerSchema,
    RepositoryCardSchema,
    RepositoryDetailSchema,
    SummarySchema,
)


def serialize_summary(
    summary: Optional[AISummary], translated_from: Optional[str] = None
) -> Optional[SummarySchema]:
    if summary is None:
        return None
    if summary.source_type == "gemini":
        disclaimer = (
            "AI-generated English summary via Google Gemini (unverified). "
            "Refer to the official GitHub repository for verified documentation."
        )
    else:
        disclaimer = (
            "Visual English summary extracted from repository README & metadata. "
            "Check the original GitHub repository for complete documentation."
        )
    return SummarySchema(
        project_explanation=summary.project_explanation,
        what_is_it=summary.what_is_it,
        problem_solved=summary.problem_solved,
        what_it_does=summary.what_it_does,
        main_features=summary.main_features,
        target_audience=summary.target_audience,
        difficulty_level=summary.difficulty_level,
        technologies=summary.technologies,
        source_type=summary.source_type,
        model_used=summary.model_used,
        translated_from=translated_from,
        is_verified=False,
        disclaimer=disclaimer,
        generated_at=summary.generated_at,
    )


def serialize_repository_card(
    db: Session,
    repo: Repository,
    include_trending_reason: bool = True,
) -> RepositoryCardSchema:
    summary_obj = ensure_instant_summary(db, repo)
    score, reason = compute_trending_metrics(
        stars=repo.stars,
        forks=repo.forks,
        created_at_str=repo.created_at_gh,
        pushed_at_str=repo.pushed_at_gh,
        updated_at_str=repo.updated_at_gh,
    )
    contributors = [
        ContributorSchema(
            login=c.get("login", ""),
            avatar_url=c.get("avatar_url", ""),
            html_url=c.get("html_url", ""),
            contributions=int(c.get("contributions", 0) or 0),
        )
        for c in repo.contributors
        if c.get("login")
    ]
    return RepositoryCardSchema(
        id=repo.id,
        github_id=repo.github_id,
        full_name=repo.full_name,
        name=repo.name,
        owner=OwnerSchema(
            login=repo.owner_login,
            avatar_url=repo.owner_avatar_url,
            html_url=repo.owner_html_url,
            type=repo.owner_type,
        ),
        description=repo.description,
        translated_from=repo.translated_from,
        stars=repo.stars,
        forks=repo.forks,
        watchers=repo.watchers,
        open_issues=repo.open_issues,
        language=repo.language,
        languages=repo.languages,
        topics=repo.topics,
        contributors=contributors,
        contributors_count=repo.contributors_count,
        html_url=repo.html_url,
        homepage=repo.homepage,
        license_name=repo.license_name,
        default_branch=repo.default_branch,
        created_at=repo.created_at_gh,
        updated_at=repo.updated_at_gh,
        pushed_at=repo.pushed_at_gh,
        trending_score=score,
        trending_reason=reason if include_trending_reason else None,
        summary=serialize_summary(summary_obj, translated_from=repo.translated_from),
    )


def serialize_repository_detail(
    db: Session,
    repo: Repository,
) -> RepositoryDetailSchema:
    card = serialize_repository_card(db, repo, include_trending_reason=True)
    return RepositoryDetailSchema(
        **card.model_dump(),
        readme_content=repo.readme_content or "",
        last_fetched_at=repo.last_fetched_at,
    )
