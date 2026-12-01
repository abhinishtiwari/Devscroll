"""Repository scrolling feed, search, detail, and English visual summary endpoints."""

from __future__ import annotations

import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from backend.ai_service import get_or_generate_summary
from backend.database import get_db
from backend.github_service import (
    discover_repositories,
    enrich_repository_details,
    fetch_single_repository,
)
from backend.schemas import (
    PaginatedRepositoriesResponse,
    RepositoryDetailSchema,
    SummarySchema,
)
from backend.serializers import (
    serialize_repository_card,
    serialize_repository_detail,
    serialize_summary,
)

router = APIRouter(prefix="/api/repositories", tags=["Repositories"])

SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")


def _validate_owner_repo(owner: str, repo: str) -> tuple[str, str]:
    o = owner.strip()
    r = repo.strip()
    if not SLUG_RE.match(o) or not SLUG_RE.match(r):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid repository owner or name format.",
        )
    return o, r


@router.get("", response_model=PaginatedRepositoriesResponse)
async def get_repositories_feed(
    page: int = Query(default=1, ge=1, le=50),
    per_page: int = Query(default=8, ge=1, le=25),
    seed: Optional[int] = Query(default=None, ge=1, le=99999999),
    db: Session = Depends(get_db),
) -> PaginatedRepositoriesResponse:
    """Fetch randomized continuous vertical scroll feed of open-source GitHub repositories."""
    result = await discover_repositories(
        db=db,
        search_text=None,
        page=page,
        per_page=per_page,
        seed=seed,
    )
    repos = result["repositories"]
    cards = [serialize_repository_card(db, r, include_trending_reason=True) for r in repos]
    total = result["total_count"]
    has_more = len(cards) == per_page

    return PaginatedRepositoriesResponse(
        items=cards,
        page=page,
        per_page=per_page,
        total_count=total,
        has_more=has_more,
        rate_limit=result["rate_limit"],
        from_cache=result["from_cache"],
        notice=result["notice"],
    )


@router.get("/search", response_model=PaginatedRepositoriesResponse)
async def search_repositories(
    q: Optional[str] = Query(default=None, max_length=160, description="Search keywords"),
    page: int = Query(default=1, ge=1, le=50),
    per_page: int = Query(default=12, ge=1, le=30),
    db: Session = Depends(get_db),
) -> PaginatedRepositoriesResponse:
    """Search public GitHub repositories with automatic English description translation."""
    result = await discover_repositories(
        db=db,
        search_text=q,
        page=page,
        per_page=per_page,
    )
    repos = result["repositories"]
    cards = [serialize_repository_card(db, r, include_trending_reason=False) for r in repos]
    total = result["total_count"]
    has_more = len(cards) == per_page and (page * per_page) < min(total, 1000)

    return PaginatedRepositoriesResponse(
        items=cards,
        page=page,
        per_page=per_page,
        total_count=total,
        has_more=has_more,
        rate_limit=result["rate_limit"],
        from_cache=result["from_cache"],
        notice=result["notice"],
    )


@router.get("/{owner}/{repo}", response_model=RepositoryDetailSchema)
async def get_repository_details(
    owner: str = Path(..., min_length=1, max_length=100),
    repo: str = Path(..., min_length=1, max_length=100),
    db: Session = Depends(get_db),
) -> RepositoryDetailSchema:
    """Fetch complete repository details, English-translated README, and visual summary."""
    o, r = _validate_owner_repo(owner, repo)
    repo_obj = await fetch_single_repository(db, o, r, enrich=True)
    if repo_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Repository '{o}/{r}' not found on GitHub or local cache.",
        )

    await get_or_generate_summary(
        db, repo_obj, force_regenerate=False, upgrade_fallback_if_gemini=True
    )
    db.refresh(repo_obj)
    return serialize_repository_detail(db, repo_obj)


@router.get("/{owner}/{repo}/summary", response_model=dict)
async def get_repository_summary_and_enrichment(
    owner: str = Path(..., min_length=1, max_length=100),
    repo: str = Path(..., min_length=1, max_length=100),
    db: Session = Depends(get_db),
) -> dict:
    """Lazy-load translated README, contributor stats, and visual English summary for an active card."""
    o, r = _validate_owner_repo(owner, repo)
    repo_obj = await fetch_single_repository(db, o, r, enrich=True)
    if repo_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Repository '{o}/{r}' not found.",
        )

    summary_obj = await get_or_generate_summary(
        db, repo_obj, force_regenerate=False, upgrade_fallback_if_gemini=True
    )
    serialized = serialize_summary(summary_obj, translated_from=repo_obj.translated_from)
    return {
        "full_name": repo_obj.full_name,
        "description": repo_obj.description,
        "translated_from": repo_obj.translated_from,
        "summary": serialized.model_dump() if serialized else None,
        "contributors_count": repo_obj.contributors_count,
        "contributors": repo_obj.contributors,
        "languages": repo_obj.languages,
        "topics": repo_obj.topics,
    }


@router.post(
    "/{owner}/{repo}/summary",
    response_model=SummarySchema,
    status_code=status.HTTP_200_OK,
)
async def regenerate_repository_summary(
    owner: str = Path(..., min_length=1, max_length=100),
    repo: str = Path(..., min_length=1, max_length=100),
    db: Session = Depends(get_db),
) -> SummarySchema:
    """Regenerate the English visual summary for a repository and persist in SQLite."""
    o, r = _validate_owner_repo(owner, repo)
    repo_obj = await fetch_single_repository(db, o, r, enrich=False)
    if repo_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Repository '{o}/{r}' not found.",
        )

    repo_obj = await enrich_repository_details(
        db, repo_obj, fetch_readme=True, fetch_extras=True, force=True
    )
    summary_obj = await get_or_generate_summary(
        db, repo_obj, force_regenerate=True, upgrade_fallback_if_gemini=True
    )
    serialized = serialize_summary(summary_obj, translated_from=repo_obj.translated_from)
    if serialized is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate repository summary.",
        )
    return serialized
