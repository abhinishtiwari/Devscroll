"""SQLite-backed caching service for GitHub API and external responses."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.models import APICache

DEFAULT_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "1800"))


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def get_cached_json(
    db: Session,
    cache_key: str,
    allow_stale: bool = False,
) -> Optional[Any]:
    """Retrieve cached JSON payload by key if unexpired (or stale when requested)."""
    stmt = select(APICache).where(APICache.cache_key == cache_key)
    entry = db.execute(stmt).scalar_one_or_none()
    if entry is None:
        return None

    now = _utc_now()
    expires_at = _ensure_aware(entry.expires_at)
    if not allow_stale and expires_at <= now:
        return None

    try:
        return json.loads(entry.response_json)
    except Exception:
        return None


def set_cached_json(
    db: Session,
    cache_key: str,
    payload: Any,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
) -> None:
    """Insert or update a cached JSON response in SQLite."""
    now = _utc_now()
    expires_at = now + timedelta(seconds=max(30, ttl_seconds))
    serialized = json.dumps(payload, default=str)

    stmt = select(APICache).where(APICache.cache_key == cache_key)
    existing = db.execute(stmt).scalar_one_or_none()
    if existing:
        existing.response_json = serialized
        existing.created_at = now
        existing.expires_at = expires_at
    else:
        db.add(
            APICache(
                cache_key=cache_key,
                response_json=serialized,
                created_at=now,
                expires_at=expires_at,
            )
        )
    db.commit()


def purge_expired_cache(db: Session) -> int:
    """Remove expired entries older than 24 hours so stale fallback stays useful."""
    cutoff = _utc_now() - timedelta(hours=24)
    result = db.execute(delete(APICache).where(APICache.expires_at < cutoff))
    db.commit()
    return result.rowcount or 0
