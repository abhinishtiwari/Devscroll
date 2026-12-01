"""FastAPI entry point for Dev Scroll — serves REST API and responsive frontend."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.ai_service import has_gemini_api_key
from backend.cache_service import purge_expired_cache
from backend.database import PROJECT_ROOT, SessionLocal, get_db, init_db
from backend.github_service import get_rate_limit_snapshot
from backend.models import AISummary, Repository
from backend.routers import repositories

FRONTEND_DIR = PROJECT_ROOT / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize SQLite schema and clean expired cache entries on startup."""
    init_db()
    with SessionLocal() as db:
        purge_expired_cache(db)
    yield


app = FastAPI(
    title="Dev Scroll API",
    description="Discover open-source GitHub projects through seamless scrolling with universal English translation and visual summaries.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


app.include_router(repositories.router)


@app.get("/api/status", tags=["System"])
async def system_status(db: Session = Depends(get_db)) -> dict:
    """Return non-sensitive platform configuration, cache counts, and API status."""
    repo_count = db.execute(select(func.count(Repository.id))).scalar() or 0
    summary_count = db.execute(select(func.count(AISummary.id))).scalar() or 0

    return {
        "status": "ok",
        "platform": "Dev Scroll",
        "gemini_configured": has_gemini_api_key(),
        "github_token_configured": bool(os.getenv("GITHUB_TOKEN", "").strip()),
        "universal_translation": True,
        "github_rate_limit": get_rate_limit_snapshot(),
        "stats": {
            "cached_repositories": repo_count,
            "stored_summaries": summary_count,
        },
    }


(FRONTEND_DIR / "css").mkdir(parents=True, exist_ok=True)
(FRONTEND_DIR / "js").mkdir(parents=True, exist_ok=True)
(FRONTEND_DIR / "assets").mkdir(parents=True, exist_ok=True)
app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")
app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="assets")


def _serve_page(filename: str) -> FileResponse:
    return FileResponse(str(FRONTEND_DIR / filename))


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
async def serve_home() -> FileResponse:
    return _serve_page("index.html")


@app.get("/explore", include_in_schema=False)
@app.get("/explore.html", include_in_schema=False)
async def serve_explore() -> FileResponse:
    return _serve_page("explore.html")


@app.get("/repository", include_in_schema=False)
@app.get("/repository.html", include_in_schema=False)
async def serve_repository_detail() -> FileResponse:
    return _serve_page("repository.html")


@app.get("/about", include_in_schema=False)
@app.get("/about.html", include_in_schema=False)
async def serve_about() -> FileResponse:
    return _serve_page("about.html")


@app.get("/robots.txt", include_in_schema=False)
async def serve_robots(request: Request) -> PlainTextResponse:
    base = str(request.base_url).rstrip("/")
    content = f"User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: {base}/sitemap.xml\n"
    return PlainTextResponse(content, media_type="text/plain")


@app.get("/sitemap.xml", include_in_schema=False)
async def serve_sitemap(request: Request) -> Response:
    base = str(request.base_url).rstrip("/")
    urls = ["/", "/explore", "/about"]
    items = "".join(
        f"<url><loc>{base}{path}</loc><changefreq>daily</changefreq><priority>{'1.0' if path == '/' else '0.8'}</priority></url>"
        for path in urls
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{items}</urlset>'
    )
    return Response(content=xml, media_type="application/xml")
