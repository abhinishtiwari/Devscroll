"""FastAPI entry point for Dev Scroll — serves REST API and responsive frontend."""

from __future__ import annotations

import asyncio
import contextlib
import os
import time
from contextlib import asynccontextmanager

import httpx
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
KEEP_ALIVE_INTERVAL = max(10, int(os.getenv("KEEP_ALIVE_INTERVAL_SECONDS", "14")))


async def _render_keep_alive_loop() -> None:
    """Ping the public Render URL (or local /api/ping) every ~14s so Render stays awake."""
    await asyncio.sleep(5)
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
        while True:
            target_base = (
                os.getenv("RENDER_EXTERNAL_URL")
                or os.getenv("PUBLIC_APP_URL")
                or ""
            ).strip().rstrip("/")
            if target_base:
                try:
                    await client.get(
                        f"{target_base}/api/ping",
                        headers={"User-Agent": "DevScroll-KeepAlive/1.0"},
                    )
                except Exception:
                    pass
            await asyncio.sleep(KEEP_ALIVE_INTERVAL)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize SQLite schema, clean expired cache entries, and start Render keep-alive."""
    init_db()
    with SessionLocal() as db:
        purge_expired_cache(db)
    keep_alive_task = asyncio.create_task(_render_keep_alive_loop())
    try:
        yield
    finally:
        keep_alive_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await keep_alive_task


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


@app.api_route("/api/ping", methods=["GET", "HEAD"], tags=["System"])
async def keep_alive_ping() -> dict:
    """Ultra-lightweight heartbeat endpoint polled every 15s to prevent Render sleep."""
    return {"ok": True, "platform": "Dev Scroll", "ts": int(time.time())}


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
