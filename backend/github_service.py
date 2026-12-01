"""GitHub REST API integration, README fetching, universal English translation, and velocity ranking."""

from __future__ import annotations

import asyncio
import base64
import json
import math
import os
import random
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from urllib.parse import parse_qs, urlparse

import httpx
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from backend.cache_service import get_cached_json, set_cached_json
from backend.models import Repository
from backend.translation_service import (
    has_foreign_text,
    translate_markdown_readme_to_english,
    translate_text_to_english,
)

GITHUB_API_BASE = "https://api.github.com"
RAW_GITHUB_BASE = "https://raw.githubusercontent.com"


def _safe_int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)).strip())
    except Exception:
        return default


REPO_REFRESH_SECONDS = _safe_int_env("REPO_REFRESH_SECONDS", 3600)
CACHE_TTL_SECONDS = _safe_int_env("CACHE_TTL_SECONDS", 1800)

_LAST_RATE_LIMIT: dict[str, Any] = {
    "limit": None,
    "remaining": None,
    "reset": None,
    "authenticated": False,
}


def get_rate_limit_snapshot() -> dict[str, Any]:
    token = os.getenv("GITHUB_TOKEN", "").strip()
    data = dict(_LAST_RATE_LIMIT)
    data["authenticated"] = bool(token)
    return data


def _github_headers(accept: str = "application/vnd.github+json") -> dict[str, str]:
    headers = {
        "Accept": accept,
        "User-Agent": "Dev-Scroll-Local-App/2.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _update_rate_limit(response: httpx.Response) -> None:
    limit = response.headers.get("x-ratelimit-limit")
    remaining = response.headers.get("x-ratelimit-remaining")
    reset = response.headers.get("x-ratelimit-reset")
    if limit is not None:
        try:
            _LAST_RATE_LIMIT["limit"] = int(limit)
        except ValueError:
            pass
    if remaining is not None:
        try:
            _LAST_RATE_LIMIT["remaining"] = int(remaining)
        except ValueError:
            pass
    if reset is not None:
        try:
            reset_ts = int(reset)
            _LAST_RATE_LIMIT["reset"] = datetime.fromtimestamp(
                reset_ts, tz=timezone.utc
            ).isoformat()
        except ValueError:
            pass


def _parse_iso(dt_str: Optional[str]) -> Optional[datetime]:
    if not dt_str:
        return None
    try:
        return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    except Exception:
        return None


def compute_trending_metrics(
    stars: int,
    forks: int,
    created_at_str: Optional[str],
    pushed_at_str: Optional[str],
    updated_at_str: Optional[str],
) -> tuple[float, str]:
    """Calculate a transparent velocity score from star growth rate and recent push freshness."""
    now = datetime.now(timezone.utc)
    created_dt = _parse_iso(created_at_str) or (now - timedelta(days=365))
    pushed_dt = _parse_iso(pushed_at_str) or _parse_iso(updated_at_str) or created_dt

    age_days = max((now - created_dt).total_seconds() / 86400.0, 2.0)
    days_since_push = max((now - pushed_dt).total_seconds() / 86400.0, 0.0)

    stars_per_day = stars / age_days
    recency_factor = math.exp(-days_since_push / 45.0)

    velocity_component = math.log10(stars_per_day + 1.0) * 38.0
    popularity_component = math.log10(max(stars, 0) + 1.0) * 11.5
    fork_component = math.log10(max(forks, 0) + 1.0) * 4.5

    if stars > 2000 and forks < (stars * 0.005):
        velocity_component *= 0.12
        popularity_component *= 0.25

    raw_score = (velocity_component * (0.45 + 0.55 * recency_factor)) + (
        (popularity_component + fork_component) * (0.55 + 0.45 * recency_factor)
    )
    score = round(raw_score, 2)

    if days_since_push < 1.5:
        push_label = "updated today"
    elif days_since_push < 7:
        push_label = f"pushed {int(round(days_since_push))}d ago"
    elif days_since_push < 30:
        push_label = f"active {int(round(days_since_push / 7))}w ago"
    else:
        push_label = f"{stars:,} stars"

    if stars_per_day >= 10:
        reason = f"~{stars_per_day:.1f} stars/day · {push_label}"
    elif stars_per_day >= 1.5:
        reason = f"+{stars_per_day:.1f} stars/day · {push_label}"
    else:
        reason = f"Active open source · {push_label}"

    return score, reason


def upsert_repository_from_github_payload(
    db: Session, item: dict[str, Any], commit: bool = True
) -> Repository:
    """Insert or update a Repository row in SQLite from a GitHub API dictionary."""
    github_id = int(item["id"])
    full_name = item["full_name"]
    owner = item.get("owner") or {}

    stmt = select(Repository).where(
        or_(Repository.github_id == github_id, Repository.full_name == full_name)
    )
    repo = db.execute(stmt).scalar_one_or_none()

    stars = int(item.get("stargazers_count", 0) or 0)
    forks = int(item.get("forks_count", 0) or 0)
    watchers = int(item.get("watchers_count", stars) or 0)
    open_issues = int(item.get("open_issues_count", 0) or 0)
    created_at_gh = item.get("created_at")
    updated_at_gh = item.get("updated_at")
    pushed_at_gh = item.get("pushed_at")

    trending_score, _ = compute_trending_metrics(
        stars=stars,
        forks=forks,
        created_at_str=created_at_gh,
        pushed_at_str=pushed_at_gh,
        updated_at_str=updated_at_gh,
    )

    topics = item.get("topics")
    topics_json = json.dumps(topics[:12]) if isinstance(topics, list) else None
    license_obj = item.get("license") or {}
    license_name = license_obj.get("spdx_id") or license_obj.get("name")
    if license_name == "NOASSERTION":
        license_name = license_obj.get("name")

    now = datetime.now(timezone.utc)

    if repo is None:
        repo = Repository(
            github_id=github_id,
            full_name=full_name,
            name=item.get("name") or full_name.split("/")[-1],
            owner_login=owner.get("login") or full_name.split("/")[0],
            owner_avatar_url=owner.get("avatar_url") or "",
            owner_html_url=owner.get("html_url") or "",
            owner_type=owner.get("type") or "User",
            description=item.get("description"),
            stars=stars,
            forks=forks,
            watchers=watchers,
            open_issues=open_issues,
            language=item.get("language"),
            topics_json=topics_json or "[]",
            html_url=item.get("html_url") or f"https://github.com/{full_name}",
            homepage=item.get("homepage") or None,
            license_name=license_name,
            default_branch=item.get("default_branch") or "main",
            created_at_gh=created_at_gh,
            updated_at_gh=updated_at_gh,
            pushed_at_gh=pushed_at_gh,
            trending_score=trending_score,
            last_fetched_at=now,
        )
        db.add(repo)
    else:
        repo.github_id = github_id
        repo.full_name = full_name
        repo.name = item.get("name") or repo.name
        repo.owner_login = owner.get("login") or repo.owner_login
        repo.owner_avatar_url = owner.get("avatar_url") or repo.owner_avatar_url
        repo.owner_html_url = owner.get("html_url") or repo.owner_html_url
        repo.owner_type = owner.get("type") or repo.owner_type
        # Preserve already-translated English description unless none stored
        if not repo.translated_from:
            repo.description = item.get("description")
        repo.stars = stars
        repo.forks = forks
        repo.watchers = watchers
        repo.open_issues = open_issues
        repo.language = item.get("language") or repo.language
        if topics_json is not None:
            repo.topics_json = topics_json
        repo.html_url = item.get("html_url") or repo.html_url
        repo.homepage = item.get("homepage") or repo.homepage
        repo.license_name = license_name or repo.license_name
        repo.default_branch = item.get("default_branch") or repo.default_branch
        repo.created_at_gh = created_at_gh or repo.created_at_gh
        repo.updated_at_gh = updated_at_gh or repo.updated_at_gh
        repo.pushed_at_gh = pushed_at_gh or repo.pushed_at_gh
        repo.trending_score = trending_score
        repo.last_fetched_at = now

    if commit:
        db.commit()
        db.refresh(repo)
    return repo


async def _ensure_english_descriptions(db: Session, repos: list[Repository]) -> None:
    """Detect and translate any non-English repository descriptions to English in parallel."""
    candidates = [r for r in repos if r.description and has_foreign_text(r.description)]
    if not candidates:
        return

    async with httpx.AsyncClient(timeout=10.0) as client:
        tasks = [translate_text_to_english(db, r.description, client=client) for r in candidates]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    dirty = False
    for repo_obj, res in zip(candidates, results):
        if isinstance(res, tuple):
            tr_text, lang_label = res
            if tr_text and tr_text != repo_obj.description:
                repo_obj.description = tr_text
                if lang_label:
                    repo_obj.translated_from = lang_label
                dirty = True
    if dirty:
        db.commit()


def _parse_last_page_from_link(link_header: Optional[str], per_page: int, fallback_len: int) -> int:
    if not link_header:
        return fallback_len
    for part in link_header.split(","):
        if 'rel="last"' in part:
            match = re.search(r"<([^>]+)>", part)
            if match:
                parsed = urlparse(match.group(1))
                qs = parse_qs(parsed.query)
                try:
                    last_page = int(qs.get("page", ["1"])[0])
                    return last_page * per_page
                except ValueError:
                    pass
    return fallback_len


def _clean_readme_markdown(raw_text: str, max_chars: int = 20000) -> str:
    cleaned = raw_text.replace("\r\n", "\n").replace("\x00", "")
    # Strip invisible HTML comments before AI/translation processing
    cleaned = re.sub(r"<!--[\s\S]*?-->", "", cleaned)
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars] + "\n\n---\n*README preview truncated — view full repository on GitHub.*"
    return cleaned


async def _fetch_raw_readme_zero_quota(
    client: httpx.AsyncClient, full_name: str, default_branch: str
) -> Optional[str]:
    """Fetch README directly from raw.githubusercontent.com without spending GitHub REST API quota."""
    branches = list(dict.fromkeys([default_branch or "main", "main", "master"]))
    for br in branches:
        for fname in ("README.md", "readme.md", "Readme.md"):
            try:
                resp = await client.get(f"{RAW_GITHUB_BASE}/{full_name}/{br}/{fname}")
                if resp.status_code == 200 and resp.text.strip():
                    return _clean_readme_markdown(resp.text)
            except Exception:
                continue
    return None


async def enrich_repository_details(
    db: Session,
    repo: Repository,
    fetch_readme: bool = True,
    fetch_extras: bool = True,
    force: bool = False,
) -> Repository:
    """
    Fetch README (translating any foreign language into English), languages, and
    contributors in parallel, persisting everything in SQLite.
    """
    now = datetime.now(timezone.utc)
    last_fetched = repo.last_fetched_at
    if last_fetched.tzinfo is None:
        last_fetched = last_fetched.replace(tzinfo=timezone.utc)
    is_fresh = (now - last_fetched).total_seconds() < REPO_REFRESH_SECONDS

    need_readme = fetch_readme and (force or repo.readme_content is None)
    # Conserve unauthenticated GitHub quota if running low
    rem = _LAST_RATE_LIMIT.get("remaining")
    low_quota = rem is not None and rem < 12 and not bool(os.getenv("GITHUB_TOKEN", "").strip())

    need_extras = (
        fetch_extras
        and not low_quota
        and (
            force
            or not is_fresh
            or repo.languages_json in ("", "{}")
            or repo.contributors_json in ("", "[]")
        )
    )

    owner, name = repo.full_name.split("/", 1)
    async with httpx.AsyncClient(timeout=14.0, follow_redirects=True) as client:
        if need_readme:
            raw_md = await _fetch_raw_readme_zero_quota(
                client, repo.full_name, repo.default_branch
            )
            if raw_md is None and not low_quota:
                try:
                    r_resp = await client.get(
                        f"{GITHUB_API_BASE}/repos/{owner}/{name}/readme",
                        headers=_github_headers(),
                    )
                    _update_rate_limit(r_resp)
                    if r_resp.status_code == 200:
                        encoded = r_resp.json().get("content", "")
                        if encoded:
                            decoded = base64.b64decode(encoded).decode("utf-8", errors="replace")
                            raw_md = _clean_readme_markdown(decoded)
                except Exception:
                    pass
            repo.readme_content = raw_md or ""

        # Universal translation: ensure README & description are in clean English
        if repo.description and has_foreign_text(repo.description):
            tr_desc, src_lang = await translate_text_to_english(db, repo.description, client=client)
            repo.description = tr_desc
            if src_lang:
                repo.translated_from = src_lang

        if repo.readme_content and has_foreign_text(repo.readme_content[:6000]):
            tr_md, md_lang = await translate_markdown_readme_to_english(
                db, repo.full_name, repo.readme_content, client=client
            )
            repo.readme_content = tr_md
            if md_lang and not repo.translated_from:
                repo.translated_from = md_lang

        if need_extras:
            async def _get_langs():
                return await client.get(
                    f"{GITHUB_API_BASE}/repos/{owner}/{name}/languages",
                    headers=_github_headers(),
                )

            async def _get_contribs():
                return await client.get(
                    f"{GITHUB_API_BASE}/repos/{owner}/{name}/contributors",
                    params={"per_page": 6, "anon": "false"},
                    headers=_github_headers(),
                )

            l_res, c_res = await asyncio.gather(_get_langs(), _get_contribs(), return_exceptions=True)

            if isinstance(l_res, httpx.Response):
                _update_rate_limit(l_res)
                if l_res.status_code == 200 and isinstance(l_res.json(), dict):
                    langs = l_res.json()
                    repo.languages_json = json.dumps(langs)
                    if not repo.language and langs:
                        repo.language = next(iter(langs.keys()))

            if isinstance(c_res, httpx.Response):
                _update_rate_limit(c_res)
                if c_res.status_code == 200 and isinstance(c_res.json(), list):
                    raw_contribs = c_res.json()
                    compact = [
                        {
                            "login": c.get("login", ""),
                            "avatar_url": c.get("avatar_url", ""),
                            "html_url": c.get("html_url", ""),
                            "contributions": int(c.get("contributions", 0) or 0),
                        }
                        for c in raw_contribs
                        if c.get("login")
                    ]
                    repo.contributors_json = json.dumps(compact)
                    repo.contributors_count = _parse_last_page_from_link(
                        c_res.headers.get("link"), 6, len(compact)
                    )

    repo.last_fetched_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(repo)
    return repo


async def fetch_single_repository(
    db: Session,
    owner: str,
    repo_name: str,
    enrich: bool = True,
) -> Optional[Repository]:
    """Retrieve a single repository by owner/repo, using SQLite cache or GitHub API."""
    full_name = f"{owner}/{repo_name}"
    stmt = select(Repository).where(Repository.full_name.ilike(full_name))
    existing = db.execute(stmt).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    should_fetch_api = True
    if existing is not None:
        last_fetched = existing.last_fetched_at
        if last_fetched.tzinfo is None:
            last_fetched = last_fetched.replace(tzinfo=timezone.utc)
        if (now - last_fetched).total_seconds() < REPO_REFRESH_SECONDS:
            should_fetch_api = False

    if should_fetch_api:
        try:
            async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
                resp = await client.get(
                    f"{GITHUB_API_BASE}/repos/{owner}/{repo_name}",
                    headers=_github_headers(),
                )
                _update_rate_limit(resp)
                if resp.status_code == 200:
                    existing = upsert_repository_from_github_payload(db, resp.json())
                elif resp.status_code == 404 and existing is None:
                    return None
        except Exception:
            if existing is None:
                return None

    if existing is not None and enrich:
        existing = await enrich_repository_details(
            db, existing, fetch_readme=True, fetch_extras=True
        )
    return existing


def _fallback_local_repositories(
    db: Session,
    search_text: Optional[str],
    page: int,
    per_page: int,
) -> tuple[list[Repository], int]:
    """Query cached SQLite repositories with SQL pagination when offline or rate-limited."""
    base_stmt = select(Repository)
    count_stmt = select(func.count(Repository.id))

    if search_text and search_text.strip():
        escaped = (
            search_text.strip()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        pattern = f"%{escaped}%"
        cond = or_(
            Repository.full_name.ilike(pattern, escape="\\"),
            Repository.description.ilike(pattern, escape="\\"),
            Repository.topics_json.ilike(pattern, escape="\\"),
        )
        base_stmt = base_stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = db.execute(count_stmt).scalar() or 0
    start = (page - 1) * per_page
    rows = (
        db.execute(
            base_stmt.order_by(desc(Repository.trending_score), desc(Repository.stars))
            .offset(start)
            .limit(per_page)
        )
        .scalars()
        .all()
    )
    return list(rows), int(total)


DISCOVERY_BUCKETS: list[tuple[str, str]] = [
    ("stars:200..1500 forks:>15", "updated"),
    ("stars:1500..8000 forks:>25", "updated"),
    ("stars:8000..40000 forks:>50", "stars"),
    ("stars:>40000 forks:>100", "updated"),
    ("topic:cli stars:>250", "stars"),
    ("topic:developer-tools stars:>300", "updated"),
    ("topic:open-source stars:>400", "updated"),
    ("stars:300..5000 forks:>20", "stars"),
]


async def _warm_discovery_bucket(db: Session, bucket_idx: int) -> Optional[str]:
    """Fetch a 24-repo slice from one discovery bucket if not recently warmed."""
    idx = bucket_idx % len(DISCOVERY_BUCKETS)
    q_fragment, sort_field = DISCOVERY_BUCKETS[idx]
    pushed_cutoff = (datetime.now(timezone.utc) - timedelta(days=90)).strftime("%Y-%m-%d")
    bucket_page = ((bucket_idx // len(DISCOVERY_BUCKETS)) % 3) + 1
    cache_key = f"ds_bucket:v3:b={idx}:p={bucket_page}"

    if get_cached_json(db, cache_key, allow_stale=False) is not None:
        return None

    query = f"{q_fragment} pushed:>{pushed_cutoff} is:public archived:false"
    try:
        async with httpx.AsyncClient(timeout=14.0, follow_redirects=True) as client:
            resp = await client.get(
                f"{GITHUB_API_BASE}/search/repositories",
                params={
                    "q": query,
                    "sort": sort_field,
                    "order": "desc",
                    "page": bucket_page,
                    "per_page": 24,
                },
                headers=_github_headers(),
            )
            _update_rate_limit(resp)
            if resp.status_code == 200:
                items = resp.json().get("items", [])
                upserted: list[Repository] = []
                for item in items:
                    upserted.append(upsert_repository_from_github_payload(db, item, commit=False))
                db.commit()
                set_cached_json(
                    db,
                    cache_key,
                    {"count": len(upserted)},
                    ttl_seconds=CACHE_TTL_SECONDS,
                )
                return None
            if resp.status_code in (403, 429):
                return (
                    "GitHub API rate limit reached — showing randomized cached projects. "
                    "Add GITHUB_TOKEN in .env for 5,000 requests/hour."
                )
    except Exception:
        return "Offline mode — showing randomized cached projects."
    return None


async def discover_repositories(
    db: Session,
    search_text: Optional[str] = None,
    page: int = 1,
    per_page: int = 8,
    seed: Optional[int] = None,
) -> dict[str, Any]:
    """
    Discover active open-source GitHub repositories with randomized session starting points
    for the scroll feed, or ranked results for keyword search.
    """
    notice: Optional[str] = None
    from_cache = False

    # 1. Explicit Keyword Search Mode (Explore page)
    if search_text and search_text.strip():
        cleaned_q = re.sub(r"[^\w\s.+#-]", " ", search_text.strip())
        query = f"{cleaned_q} is:public archived:false"
        cache_key = f"ds_search:v3:q={cleaned_q.lower()}:p={page}:pp={per_page}"
        cached = get_cached_json(db, cache_key, allow_stale=False)
        repo_models: list[Repository] = []
        total_count = 0

        if cached is not None and cached.get("full_names"):
            from_cache = True
            full_names = cached["full_names"]
            total_count = int(cached.get("total_count", len(full_names)))
            stmt = select(Repository).where(Repository.full_name.in_(full_names))
            found = {r.full_name: r for r in db.execute(stmt).scalars().all()}
            repo_models = [found[fn] for fn in full_names if fn in found]

        if not repo_models:
            try:
                async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
                    resp = await client.get(
                        f"{GITHUB_API_BASE}/search/repositories",
                        params={
                            "q": query,
                            "sort": "stars",
                            "order": "desc",
                            "page": page,
                            "per_page": per_page,
                        },
                        headers=_github_headers(),
                    )
                    _update_rate_limit(resp)
                    if resp.status_code == 200:
                        data = resp.json()
                        items = data.get("items", [])
                        total_count = int(data.get("total_count", len(items)))
                        upserted = [
                            upsert_repository_from_github_payload(db, item, commit=False)
                            for item in items
                        ]
                        db.commit()
                        for r in upserted:
                            db.refresh(r)
                        repo_models = upserted[:per_page]
                        await _ensure_english_descriptions(db, repo_models)
                        if repo_models:
                            set_cached_json(
                                db,
                                cache_key,
                                {
                                    "full_names": [r.full_name for r in repo_models],
                                    "total_count": total_count,
                                },
                                ttl_seconds=CACHE_TTL_SECONDS,
                            )
                    else:
                        repo_models, total_count = _fallback_local_repositories(
                            db, search_text, page, per_page
                        )
                        from_cache = True
            except Exception:
                repo_models, total_count = _fallback_local_repositories(
                    db, search_text, page, per_page
                )
                from_cache = True

        return {
            "repositories": repo_models,
            "total_count": total_count,
            "from_cache": from_cache,
            "notice": notice,
            "rate_limit": get_rate_limit_snapshot(),
        }

    # 2. Randomized Continuous Scroll Feed Mode (No fixed #1 starting point!)
    effective_seed = seed if seed is not None else random.SystemRandom().randint(100000, 999999)
    bucket_choice = abs(effective_seed + (page - 1) * 7) % (len(DISCOVERY_BUCKETS) * 3)
    notice = await _warm_discovery_bucket(db, bucket_choice)

    all_repos = list(db.execute(select(Repository)).scalars().all())
    # If pool is nearly empty on very first boot, try one fallback bucket
    if len(all_repos) < per_page:
        await _warm_discovery_bucket(db, 0)
        all_repos = list(db.execute(select(Repository)).scalars().all())

    # Deterministic shuffle per session seed so every reload starts fresh without session duplicates
    rng = random.Random(effective_seed)
    rng.shuffle(all_repos)

    total_pool = len(all_repos)
    start = (page - 1) * per_page
    selected = all_repos[start : start + per_page]
    await _ensure_english_descriptions(db, selected)

    return {
        "repositories": selected,
        "total_count": max(total_pool, 200),
        "from_cache": True,
        "notice": notice,
        "rate_limit": get_rate_limit_snapshot(),
    }
