"""Automated test suite for Dev Scroll backend, universal translation helpers, SQLite cache, and API routes."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.cache_service import get_cached_json, set_cached_json
from backend.database import Base, get_db
from backend.github_service import compute_trending_metrics, upsert_repository_from_github_payload
from backend.main import app
from backend.translation_service import format_lang_code, has_foreign_text


@pytest.fixture()
def db_and_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db_file = tmp_path / "test_dev_scroll.db"
    engine = create_engine(
        f"sqlite:///{test_db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    with TestingSessionLocal() as session:
        repo1 = upsert_repository_from_github_payload(
            session,
            {
                "id": 100001,
                "name": "fastapi",
                "full_name": "fastapi/fastapi",
                "owner": {
                    "login": "fastapi",
                    "avatar_url": "https://avatars.githubusercontent.com/u/156354296?v=4",
                    "html_url": "https://github.com/fastapi",
                    "type": "Organization",
                },
                "description": "FastAPI framework, high performance, easy to learn, fast to code, ready for production",
                "stargazers_count": 82500,
                "forks_count": 7100,
                "watchers_count": 82500,
                "open_issues_count": 120,
                "language": "Python",
                "topics": ["python", "fastapi", "rest-api", "async"],
                "html_url": "https://github.com/fastapi/fastapi",
                "license": {"spdx_id": "MIT"},
                "default_branch": "master",
                "created_at": "2018-12-08T08:00:00Z",
                "updated_at": "2026-11-29T12:00:00Z",
                "pushed_at": "2026-11-29T14:00:00Z",
            },
        )
        repo1.readme_content = (
            "# FastAPI\n\nFastAPI is a modern, high-performance web framework for building APIs with Python.\n\n"
            "- Very high performance on par with NodeJS and Go\n"
            "- Automatic interactive OpenAPI documentation\n"
            "- Intuitive editor support and type validation\n"
        )
        session.commit()

        upsert_repository_from_github_payload(
            session,
            {
                "id": 100002,
                "name": "deno",
                "full_name": "denoland/deno",
                "owner": {
                    "login": "denoland",
                    "avatar_url": "https://avatars.githubusercontent.com/u/42048915?v=4",
                    "html_url": "https://github.com/denoland",
                    "type": "Organization",
                },
                "description": "A modern runtime for JavaScript and TypeScript.",
                "stargazers_count": 98000,
                "forks_count": 5400,
                "language": "Rust",
                "topics": ["typescript", "javascript", "rust", "runtime"],
                "html_url": "https://github.com/denoland/deno",
                "created_at": "2018-05-15T00:00:00Z",
                "updated_at": "2026-11-28T10:00:00Z",
                "pushed_at": "2026-11-28T10:00:00Z",
            },
        )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "")

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield TestingSessionLocal, client
    app.dependency_overrides.clear()


def test_dev_scroll_pages_and_removed_routes(db_and_client):
    _, client = db_and_client
    for route in ("/", "/explore.html", "/repository.html", "/about.html"):
        res = client.get(route)
        assert res.status_code == 200
        assert "Dev Scroll" in res.text
        assert "X-Content-Type-Options" in res.headers

    # Extra features (bookmarks & likes) must be removed
    assert client.get("/api/bookmarks").status_code == 404
    assert client.post("/api/likes", json={"full_name": "fastapi/fastapi"}).status_code == 404

    status_res = client.get("/api/status")
    assert status_res.status_code == 200
    body = status_res.json()
    assert body["platform"] == "Dev Scroll"
    assert body["universal_translation"] is True

    ping_res = client.get("/api/ping")
    assert ping_res.status_code == 200
    assert ping_res.json()["ok"] is True

    assert client.get("/robots.txt").status_code == 200
    assert client.get("/sitemap.xml").status_code == 200


def test_scroll_feed_and_search(db_and_client):
    _, client = db_and_client
    feed_res = client.get("/api/repositories?per_page=5")
    assert feed_res.status_code == 200
    data = feed_res.json()
    assert len(data["items"]) >= 2
    first = data["items"][0]
    assert first["summary"] is not None
    assert len(first["summary"]["main_features"]) >= 3

    search_res = client.get("/api/repositories/search?q=fastapi")
    assert search_res.status_code == 200
    assert search_res.json()["items"][0]["full_name"] == "fastapi/fastapi"


def test_repository_detail_and_summary_refresh(db_and_client):
    _, client = db_and_client
    detail = client.get("/api/repositories/fastapi/fastapi")
    assert detail.status_code == 200
    payload = detail.json()
    assert payload["full_name"] == "fastapi/fastapi"
    assert "FastAPI is a modern" in payload["readme_content"]

    regen = client.post("/api/repositories/fastapi/fastapi/summary")
    assert regen.status_code == 200
    assert regen.json()["difficulty_level"] in ("Beginner", "Intermediate", "Advanced")


def test_universal_translation_detection_and_metrics(db_and_client):
    SessionFactory, _ = db_and_client
    assert has_foreign_text("这是一个每日股票分析系统") is True
    assert has_foreign_text("ఇది ఓపెన్ సోర్స్ ప్రాజెక్ట్") is True
    assert has_foreign_text("Fast modern Python API framework") is False
    assert format_lang_code("zh-CN") == "Chinese"
    assert format_lang_code("te") == "Telugu"

    with SessionFactory() as db:
        set_cached_json(db, "test:key", {"hello": "world"}, ttl_seconds=120)
        assert get_cached_json(db, "test:key") == {"hello": "world"}

    score_fast, _ = compute_trending_metrics(
        stars=5000,
        forks=400,
        created_at_str="2026-11-01T00:00:00Z",
        pushed_at_str="2026-11-30T00:00:00Z",
        updated_at_str="2026-11-30T00:00:00Z",
    )
    assert score_fast > 0
