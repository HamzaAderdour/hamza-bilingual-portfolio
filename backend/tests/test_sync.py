from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from qdrant_client import AsyncQdrantClient
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import assistant, sync
from app.chat_cache import ChatCache
from app.api import create_app
from app.db import Base, Project


async def test_publish_retry_and_rollback(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite://")

    @event.listens_for(engine.sync_engine, "connect")
    def local_lock_functions(connection, _):
        for name in ("pg_try_advisory_xact_lock", "pg_advisory_xact_lock"):
            connection.create_function(name, 1, lambda _: 1)

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    settings = SimpleNamespace(github_username="Test", cors_origins=[], admin_sync_token="test-token")
    runtime = SimpleNamespace(
        settings=settings,
        chat_cache=ChatCache(),
        sessions=async_sessionmaker(engine),
        qdrant=AsyncQdrantClient(":memory:"),
    )

    def record(index, revision):
        row = dict(
            id=index,
            owner="test",
            revision=revision,
            cover_image_url="https://example.org/old.webp" if revision=="old" and index==1 else None,
            featured_order=index,
            manifest={"category": "internship", "start_date": "2026-04"} if index == 1 else {},
            card={"name": str(index), "repositoryUrl": f"https://example.org/{index}"},
        )
        return row, [("Data", "Sample evidence")]

    records = AsyncMock(return_value=[record(2, "old"), record(1, "old")])
    embedded = AsyncMock(return_value=[[1.0] * sync.DIMENSIONS])
    monkeypatch.setattr(sync, "fetch_repositories", records)
    monkeypatch.setattr(sync, "embed", embedded)
    try:
        for _ in range(2):
            assert await sync.synchronize(runtime) == {"repositories": 2, "chunks": 2}
        assert (await runtime.qdrant.count(sync.COLLECTION)).count == 2
        app = create_app(settings)
        app.state.runtime = runtime
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as http:
            assert [p["coverImageUrl"] for p in (await http.get("/projects/featured")).json()] == ["https://example.org/old.webp", None]
            assert [
                p["name"]
                for p in (await http.get("/projects/featured?username=TEST")).json()
            ] == ["1", "2"]
            first, second = (await http.get("/projects/featured")).json()
            assert first["category"] == "internship"
            assert first["start_date"] == "2026-04"
            assert "category" not in second
            assert (await http.get("/projects/featured?username=other")).json() == []

        cached = await assistant.featured_context(runtime, "test")
        assert [row.revision for row in cached] == ["old", "old"]
        records.return_value = [record(1, "new"), record(2, "new")]
        embedded.side_effect = [
            [[1.0] * sync.DIMENSIONS],
            RuntimeError("embedding unavailable"),
        ]
        with pytest.raises(RuntimeError):
            await sync.synchronize(runtime)
        async with runtime.sessions() as session:
            assert list(await session.scalars(select(Project.revision))) == [
                "old",
                "old",
            ]
        assert runtime.chat_cache.projects.peek("test") is cached
        embedded.side_effect = None
        records.return_value = [record(1, "new")]
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as http:
            headers = {"X-Admin-Token": "test-token"}
            assert (await http.post("/admin/sync-github", headers=headers)).status_code == 200
            assert runtime.chat_cache.projects.peek("test") is None
            assert [row.revision for row in await assistant.featured_context(runtime, "test")] == ["new"]
        async with runtime.sessions() as session:
            assert (await session.get(Project, 1)).cover_image_url is None
        points, _ = await runtime.qdrant.scroll(sync.COLLECTION)
        assert [point.payload["version"] for point in points] == ["1:new"]

        async def fail_cleanup(*args, **kwargs):
            assert runtime.chat_cache.projects.peek("test") is None
            raise RuntimeError("cleanup failed")

        monkeypatch.setattr(runtime.qdrant, "delete", fail_cleanup)
        records.return_value = [record(1, "latest")]
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as http:
            assert (await http.post("/admin/sync-github", headers=headers)).status_code == 502
        assert [row.revision for row in await assistant.featured_context(runtime, "test")] == ["latest"]
    finally:
        await runtime.qdrant.close()
        await engine.dispose()


@pytest.mark.parametrize("explicit,existing,expected", [
    ("media/my cover.jpg", {"media/my cover.jpg", "assets/cover.webp"}, "media/my%20cover.jpg"),
    ("missing.jpg", {"assets/cover.png", "assets/cover.jpg"}, "assets/cover.png"),
    (None, set(), None),
])
async def test_cover_resolution(explicit, existing, expected):
    def respond(request):
        assert request.url.params["ref"] == "abc"
        path = request.url.path.split("/contents/")[1]
        return httpx.Response(200, json={"type":"file"}) if path in existing else httpx.Response(404)
    async with httpx.AsyncClient(base_url="https://api.github.com", transport=httpx.MockTransport(respond)) as client:
        url = await sync.cover_url(client, "owner/repo", "abc", explicit)
        assert url == (f"https://raw.githubusercontent.com/owner/repo/abc/{expected}" if expected else None)


async def test_cover_service_failure():
    async with httpx.AsyncClient(base_url="https://api.github.com", transport=httpx.MockTransport(lambda _: httpx.Response(403))) as client:
        with pytest.raises(httpx.HTTPStatusError):
            await sync.cover_url(client, "owner/repo", "abc", None)
        with pytest.raises(ValueError):
            await sync.cover_url(client, "owner/repo", "abc", "../outside.jpg")


@pytest.mark.parametrize("demo_fields,expected", [
    pytest.param({"demo_url": "https://meethamza.cv"}, "https://meethamza.cv/", id="override"),
    pytest.param({}, "https://original.example", id="omitted"),
    pytest.param({"demo_url": None}, None, id="explicit-null"),
])
async def test_manifest_demo_url_resolution(demo_fields, expected):
    from base64 import b64encode
    from pathlib import Path

    manifest_path = Path(__file__).resolve().parents[2] / "portfolio.json"
    manifest = sync.Manifest.model_validate_json(manifest_path.read_text())
    assert manifest.category == "personal"
    assert manifest.cover_image == "docs/portfolio-cover.png"
    assert (manifest_path.parent / manifest.cover_image).is_file()
    data = manifest.model_dump(mode="json", exclude={"demo_url"}) | demo_fields
    repo = {
        "name": "hamza-bilingual-portfolio", "full_name": "owner/hamza-bilingual-portfolio",
        "private": False, "topics": ["portfolio-featured"], "default_branch": "main", "id": 8,
        "description": "Portfolio", "language": "TypeScript", "html_url": "https://example.org/repo",
        "homepage": "https://original.example", "stargazers_count": 0,
    }

    def respond(request):
        path = request.url.path
        if path == "/users/owner/repos":
            return httpx.Response(200, json=[repo])
        if path.endswith("/commits/main"):
            return httpx.Response(200, json={"sha": "revision"})
        assert request.url.params["ref"] == "revision"
        if path.endswith("/portfolio.json"):
            import json
            body = json.dumps(data)
        elif path.endswith("/README.md"):
            body = "## Architecture\nPortfolio overview"
        else:
            assert path.endswith("/docs/portfolio-cover.png")
            return httpx.Response(200, json={"type": "file"})
        return httpx.Response(200, json={"content": b64encode(body.encode()).decode()})

    async with httpx.AsyncClient(
        base_url="https://api.github.com", transport=httpx.MockTransport(respond),
    ) as github:
        runtime = SimpleNamespace(settings=SimpleNamespace(github_username="owner"), github=github)
        (row, _), = await sync.fetch_repositories(runtime)
    if expected is None:
        assert "demoUrl" not in row["card"]
    else:
        assert row["card"]["demoUrl"] == expected
    assert row["cover_image_url"].endswith("/revision/docs/portfolio-cover.png")
    assert row["manifest"]["featured_order"] == 0
    assert row["manifest"]["domain_fr"] == manifest.domain_fr and manifest.domain_fr
