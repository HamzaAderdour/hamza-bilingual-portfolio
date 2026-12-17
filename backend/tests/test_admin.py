from base64 import b64decode
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from PIL import Image
from pypdf import PdfWriter
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import api
from app.admin import COOKIE, LOGIN_LIMIT
from app.chat_cache import ChatCache
from app.db import Base, Contact, PortfolioAsset, PortfolioContent
from app.portfolio import DEFAULTS, PDF_LIMIT, seed_content, seed_portrait

ORIGIN = "https://portfolio.example"
PASSWORD = "local-test-password"
ORIGIN_HEADER = {"origin": ORIGIN}


@pytest.fixture
async def dashboard():
    engine = create_async_engine("sqlite+aiosqlite://")
    settings = SimpleNamespace(
        cors_origins=[], github_username="Tester", admin_sync_token="automation-token",
        admin_password=PASSWORD, admin_session_secret="x" * 32, admin_origin=ORIGIN,
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await seed_content(connection)
    app = api.create_app(settings)
    app.state.runtime = SimpleNamespace(settings=settings, sessions=async_sessionmaker(engine), chat_cache=ChatCache())
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=ORIGIN, headers=ORIGIN_HEADER,
        ) as http:
            yield http, app, engine
    finally:
        await engine.dispose()


async def login(http):
    response = await http.post("/admin/login", json={"password": PASSWORD})
    assert response.status_code == 200
    # FastAPI is mounted at /api by the frontend proxy. Test its routes directly.
    http.cookies.set(COOKIE, response.cookies[COOKIE], path="/")
    return response


async def test_auth_revocation_origin_and_automation(dashboard, monkeypatch):
    http, _, _ = dashboard
    sync = AsyncMock(return_value={"repositories": 7, "chunks": 63})
    monkeypatch.setattr(api, "synchronize", sync)
    for path, method in [
        ("/admin/contact-notes", "GET"), ("/admin/contact-notes/1", "DELETE"),
        ("/admin/assets/cv_fr", "POST"), ("/admin/sync-github", "POST"),
    ]:
        assert (await http.request(method, path)).status_code == 401
    assert (await http.post("/admin/login", json={"password": PASSWORD}, headers={"origin": "https://other.example"})).status_code == 403
    oversized = await http.post("/admin/login", content=b"x" * 4097)
    assert oversized.status_code == 413
    response = await login(http)
    cookie = response.headers["set-cookie"].lower()
    for value in ("httponly", "secure", "samesite=lax", "path=/api/admin"):
        assert value in cookie
    session = await http.get("/admin/session")
    assert session.json()["authenticated"]
    assert session.headers["cache-control"] == "no-store"
    assert (await http.post("/admin/sync-github", headers={"origin": "https://other.example"})).status_code == 403
    assert (await http.post("/admin/sync-github")).status_code == 200
    old = response.cookies[COOKIE]
    assert (await http.post("/admin/logout")).status_code == 204
    http.cookies.set(COOKIE, old, path="/")
    assert not (await http.get("/admin/session")).json()["authenticated"]
    assert (await http.post("/admin/sync-github", headers={"X-Admin-Token": "automation-token"})).status_code == 200
    assert sync.await_count == 2


async def test_persistent_throttle(dashboard):
    http, _, _ = dashboard
    for _ in range(LOGIN_LIMIT):
        assert (await http.post("/admin/login", json={"password": "bad"})).status_code == 401
    result = await http.post("/admin/login", json={"password": PASSWORD})
    assert result.status_code == 429
    assert result.headers["retry-after"].isdigit()


async def test_seed_save_conflict_and_live_assistant(dashboard):
    http, app, engine = dashboard
    before = (await http.get("/portfolio/content")).json()
    assert before == {"revision": 1, "content": DEFAULTS, "assets": {}}
    body = {"revision": 1, "content": deepcopy(before["content"])}
    body["content"]["bio"]["en"]["availability"] = "Available August 2030"
    body["content"]["education"][0]["fr"]["school"] = "Example Engineering School"
    assert (await http.put("/admin/content", json=body)).status_code == 401
    await login(http)
    question = {"message": "When is Hamza available?", "language": "en"}
    assert "Jan/Feb 2027" in (await http.post("/assistant/stream", json=question | {"pace": False})).text
    cache = app.state.runtime.chat_cache.content
    assert cache.peek(1) is not None
    result = await http.put("/admin/content", json=body)
    assert cache.peek(1) is None
    assert "August 2030" in (await http.post("/assistant/stream", json=question | {"pace": False})).text
    assert result.status_code == 200 and result.json()["revision"] == 2
    assert (await http.put("/admin/content", json=body)).status_code == 409
    async with engine.begin() as connection:
        await seed_content(connection)
    assert (await http.get("/portfolio/content")).json() == result.json()
    for question, changed in [
        ("When is Hamza available?", "August 2030"),
        ("fin kay9ra hamza", "Example Engineering School"),
    ]:
        reply = await http.post("/assistant/stream", json={"message": question, "language": "fr", "pace": False})
        assert reply.status_code == 200 and changed in reply.text


async def test_asset_validation_etag_and_replacement(dashboard):
    http, _, _ = dashboard
    await login(http)
    assert (await http.get("/assets/cv/fr")).status_code == 404
    pdf = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(pdf)
    data = pdf.getvalue()
    kind = {"content-type": "application/pdf"}
    assert (await http.post("/admin/assets/cv_fr", content=b"%PDF-invalid", headers=kind)).status_code == 422
    assert (await http.post("/admin/assets/cv_fr", content=b"x" * (PDF_LIMIT + 1), headers=kind)).status_code == 413
    assert (await http.post("/admin/assets/cv_fr", content=data, headers=kind)).status_code == 200
    result = await http.get("/assets/cv/fr")
    assert result.content == data and result.headers["content-disposition"] == 'attachment; filename="CV_FR.pdf"'
    assert (await http.get("/assets/cv/fr", headers={"If-None-Match": result.headers["etag"]})).status_code == 304
    assert (await http.post("/admin/assets/cv_fr", content=data, headers=kind)).status_code == 200
    assert (await http.post("/admin/assets/cv_fr", content=b"broken", headers=kind)).status_code == 422
    assert (await http.get("/assets/cv/fr")).content == data

    image = BytesIO()
    Image.new("RGB", (30, 40), "navy").save(image, "PNG")
    assert (await http.post("/admin/assets/portrait", content=image.getvalue(),
                            headers={"content-type": "image/jpeg"})).status_code == 422
    assert (await http.post("/admin/assets/portrait", content=image.getvalue(),
                            headers={"content-type": "image/png"})).status_code == 200
    portrait = await http.get("/assets/portrait")
    assert portrait.headers["content-type"] == "image/webp"
    assert Image.open(BytesIO(portrait.content)).size == (30, 40)
    assert set((await http.get("/portfolio/content")).json()["assets"]) == {"cv_fr", "portrait"}


async def test_paginated_inbox_and_delete(dashboard):
    http, app, _ = dashboard
    await login(http)
    async with app.state.runtime.sessions.begin() as session:
        session.add_all(Contact(name=f"Sender {i}", contact="Test", message="Test recruiter note") for i in range(27))
    response = (await http.get("/admin/contact-notes")).json()
    assert len(response["items"]) == 25 and response["items"][0]["name"] == "Sender 26"
    tail = (await http.get("/admin/contact-notes", params={"before": response["next"]})).json()
    assert len(tail["items"]) == 2 and tail["next"] is None
    assert tail["items"][0]["contact"] == "Test"
    assert tail["items"][0]["email"] is None and tail["items"][0]["company"] is None
    latest = response["items"][0]["id"]
    assert (await http.delete(f"/admin/contact-notes/{latest}")).status_code == 204
    assert (await http.delete(f"/admin/contact-notes/{latest}")).status_code == 404
    assert (await http.get("/admin/contact-notes")).json()["items"][0]["id"] == latest - 1


async def test_languages_backfill_only_missing_data(dashboard):
    http, app, engine = dashboard
    async with app.state.runtime.sessions.begin() as session:
        row = await session.get(PortfolioContent, 1)
        legacy = deepcopy(row.content)
        del legacy["languages"]
        legacy["bio"]["en"]["headline"] = "Existing edited profile"
        row.content = legacy
        row.revision = 9
    async with engine.begin() as connection:
        await seed_content(connection)
        await seed_content(connection)
    response = (await http.get("/portfolio/content")).json()
    assert response["revision"] == 10
    assert response["content"] == {**legacy, "languages": DEFAULTS["languages"]}

    await login(http)
    response["content"]["languages"] = []
    del response["assets"]
    assert (await http.put("/admin/content", json=response)).status_code == 200
    async with engine.begin() as connection:
        await seed_content(connection)
    saved = (await http.get("/portfolio/content")).json()
    assert saved["revision"] == 11 and saved["content"]["languages"] == []


async def test_languages_and_icon_save_refreshes_answers_and_prompt(dashboard):
    http, app, _ = dashboard
    await login(http)
    body = {"revision": 1, "content": deepcopy(DEFAULTS)}
    entries = body["content"]["languages"]
    entries.reverse()
    entries[0]["level_en"] = "Advanced C1"
    entries[0]["level_fr"] = "Avancé C1"
    entries.append(dict(id="spanish", name_fr="Espagnol", name_en="Spanish",
                        level_fr="Intermédiaire B1", level_en="Intermediate B1"))
    body["content"]["skills"][0]["icon"] = "apachespark"
    body["content"]["languages"].append(deepcopy(entries[-1]))
    assert (await http.put("/admin/content", json=body)).status_code == 422
    entries.pop()
    assert (await http.put("/admin/content", json=body)).status_code == 200
    saved = (await http.get("/portfolio/content")).json()["content"]
    assert saved["languages"] == entries and saved["skills"][0]["icon"] == "apachespark"

    for question, ui_language, expected in [
        ("What languages does Hamza speak?", "fr", "**English** · Advanced C1"),
        ("Quel est son niveau en anglais ?", "en", "**Anglais** · Avancé C1"),
        ("Does Hamza speak Spanish?", "en", "**Spanish** · Intermediate B1"),
    ]:
        reply = await http.post("/assistant/stream", json={"message": question, "language": ui_language})
        events = [json.loads(line) for line in reply.text.splitlines()]
        assert expected in "".join(event["text"] for event in events[:-1])
        assert events[-1] == {"type": "sources", "sources": []}

    stream = MagicMock()
    stream.__aenter__.return_value = stream
    stream.__aiter__.return_value = [
        SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="Summary"))]),
    ]
    runtime = app.state.runtime
    runtime.settings.groq_model = "test"
    runtime.groq = MagicMock()
    create = AsyncMock(return_value=stream)
    runtime.groq.chat.completions.create = create
    reply = await http.post("/assistant/stream", json={"message": "Summarize Hamza's profile", "language": "en"})
    assert reply.status_code == 200
    prompt = create.await_args.kwargs["messages"][0]["content"]
    assert json.JSONDecoder().raw_decode(prompt.split("Verified profile: ", 1)[1])[0]["languages"] == entries


async def test_shipped_copy_migration_preserves_custom_values(dashboard):
    http, app, engine = dashboard
    legacy = deepcopy(DEFAULTS)
    legacy["bio"]["en"]["availability"] = "Jan/Feb 2027 — 6-Month PFE"
    legacy["bio"]["fr"]["availability"] = "Personnalisé"
    legacy["education"][0]["en"].update(
        school="FST El Mohammedia", name="Engineering cycle in Data Science and Computer Science",
        period="My custom dates",
    )
    kafka = next(skill for skill in legacy["skills"] if skill["icon"] == "apachekafka")
    kafka["fr"] = "Diffusion d’événements et ingestion temps réel."
    legacy["languages"] = []
    async with app.state.runtime.sessions.begin() as session:
        row = await session.get(PortfolioContent, 1)
        row.content = legacy
    async with engine.begin() as connection:
        await seed_content(connection)
        await seed_content(connection)

    saved = (await http.get("/portfolio/content")).json()
    assert saved["revision"] == 2
    assert saved["content"]["bio"]["en"]["availability"] == DEFAULTS["bio"]["en"]["availability"]
    assert saved["content"]["bio"]["fr"]["availability"] == "Personnalisé"
    assert saved["content"]["education"][0]["en"] == {
        **DEFAULTS["education"][0]["en"], "period": "My custom dates",
    }
    assert saved["content"]["skills"] == DEFAULTS["skills"]
    assert saved["content"]["languages"] == []


async def test_existing_portrait_gets_cached_derivatives_without_replacing_original(dashboard):
    http, app, engine = dashboard
    image = BytesIO()
    Image.new("RGB", (1350, 1800), "navy").save(image, "WEBP")
    original = image.getvalue()
    original_tag = sha256(original).hexdigest()
    async with app.state.runtime.sessions.begin() as session:
        session.add(PortfolioAsset(key="portrait", data=original, content_type="image/webp", etag=original_tag))
    async with engine.begin() as connection:
        await seed_portrait(connection)
        await seed_portrait(connection)
    async with app.state.runtime.sessions() as session:
        assert (await session.get(PortfolioAsset, "portrait")).data == original

    profile = (await http.get("/portfolio/content")).json()
    version = profile["assets"]["portrait"]
    assert version != original_tag
    assert set(profile["assets"]) == {"portrait"}
    preview = Image.open(BytesIO(b64decode(profile["portraitPreview"])))
    assert preview.size == (160, 213)
    response = await http.get("/assets/portrait", params={"v": version})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert response.headers["vercel-cdn-cache-control"] == "public, max-age=31536000"
    assert response.headers["etag"] == f'"{version}"'
    assert Image.open(BytesIO(response.content)).size == (900, 1200)
    assert len(response.content) < len(original)
    cached = await http.get("/assets/portrait", params={"v": version}, headers={"If-None-Match": f'"{version}"'})
    assert cached.status_code == 304 and cached.headers["cache-control"].endswith("immutable")
    assert (await http.get("/assets/portrait", params={"v": original_tag})).headers["cache-control"] == "no-store"
    assert (await http.get("/assets/portrait")).headers["cache-control"] == "public, max-age=0, must-revalidate"

    await login(http)
    replacement = BytesIO()
    Image.new("RGB", (800, 1000), "green").save(replacement, "PNG")
    upload = await http.post("/admin/assets/portrait", content=replacement.getvalue(),
                             headers={"content-type": "image/png"})
    assert upload.status_code == 200
    updated = (await http.get("/portfolio/content")).json()
    assert updated["assets"]["portrait"] == upload.json()["etag"] != version
    assert updated["portraitPreview"] != profile["portraitPreview"]
    assert (await http.get("/assets/portrait", params={"v": version})).headers["cache-control"] == "no-store"


@pytest.mark.parametrize("edited", [False, True])
async def test_skill_categories_preserve_edits_and_seed_missing_shipped_technologies(dashboard, edited):
    http, app, engine = dashboard
    legacy = deepcopy(DEFAULTS["skills"][:11])
    for skill in legacy:
        del skill["category"]
    if edited:
        legacy[0]["color"] = "#abcdef"
        legacy.reverse()
    async with app.state.runtime.sessions.begin() as session:
        row = await session.get(PortfolioContent, 1)
        row.content = {**row.content, "skills": legacy}
    async with engine.begin() as connection:
        await seed_content(connection)
        await seed_content(connection)

    profile = (await http.get("/portfolio/content")).json()
    assert profile["revision"] == 2
    skills = profile["content"]["skills"]
    if edited:
        assert [{k: v for k, v in skill.items() if k != "category"} for skill in skills] == legacy
    else:
        assert skills == DEFAULTS["skills"]
    assert {skill["category"] for skill in skills} == {"data", "ai", "full-stack", "platforms"}

    await login(http)
    profile["content"]["skills"][0]["category"] = "unknown"
    body = {key: profile[key] for key in ("content", "revision")}
    assert (await http.put("/admin/content", json=body)).status_code == 422
    profile["content"]["skills"][0]["category"] = "ai"
    response = await http.put("/admin/content", json=body)
    assert response.status_code == 200 and response.json()["content"]["skills"][0]["category"] == "ai"
