import hmac
import re
import secrets
import time
from hashlib import sha256
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import Field, ValidationError
from sqlalchemy import delete, event, select, update
from starlette.concurrency import run_in_threadpool

from .db import AdminLoginWindow, AdminSession, Contact, PortfolioContent
from .portfolio import (
    AssetKey, Content, IMAGE_LIMIT, PDF_LIMIT, StrictModel, content_payload,
    insert_for, store_asset, upload_bytes, validate_upload,
)

COOKIE = "portfolio_admin"
COOKIE_PATH = "/api/admin"
SESSION_TTL = 8 * 60 * 60
LOGIN_WINDOW = 300
LOGIN_LIMIT = 10
router = APIRouter(prefix="/admin")


def origin(settings):
    return getattr(settings, "admin_origin", "").rstrip("/")


def enabled(settings):
    url = urlsplit(origin(settings))
    safe_origin = url.scheme == "https" or (
        url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"}
    )
    return (
        safe_origin and url.hostname and not (url.path or url.query or url.fragment or url.username)
        and len(getattr(settings, "admin_password", "")) >= 12
        and len(getattr(settings, "admin_session_secret", "")) >= 32
    )


def verify_origin(request, settings):
    if request.headers.get("origin") != origin(settings):
        raise HTTPException(403, "Origin not allowed")


def signature(settings, token):
    key = hmac.digest(settings.admin_session_secret.encode(), settings.admin_password.encode(), "sha256")
    return hmac.new(key, token.encode(), "sha256").hexdigest()


async def authenticated(request):
    runtime = getattr(request.app.state, "runtime", None)
    if runtime is None or not enabled(runtime.settings):
        return None
    settings = runtime.settings
    cookie = request.cookies.get(COOKIE, "")
    if not re.fullmatch(r"[0-9a-f]{64}\.[0-9a-f]{64}", cookie):
        return None
    token, mac = cookie.split(".")
    if not hmac.compare_digest(signature(settings, token), mac):
        return None
    digest = sha256(token.encode()).hexdigest()
    async with runtime.sessions() as session:
        record = await session.get(AdminSession, digest)
        return digest if record and record.expires > time.time() else None


async def require_admin(request: Request):
    if not await authenticated(request):
        raise HTTPException(401, "Sign in required")
    runtime = request.app.state.runtime
    if request.method not in {"GET", "HEAD"}:
        verify_origin(request, runtime.settings)
    return runtime


class Login(StrictModel):
    password: str = Field(min_length=1, max_length=512)


class Save(StrictModel):
    revision: int = Field(ge=1)
    content: Content


@router.get("/session")
async def session_state(request: Request):
    runtime = request.app.state.runtime
    return {"enabled": bool(enabled(runtime.settings)), "authenticated": bool(await authenticated(request))}


@router.post("/login")
async def login(request: Request, response: Response):
    runtime = request.app.state.runtime
    settings = runtime.settings
    if not enabled(settings):
        raise HTTPException(503, "Admin login is disabled")
    verify_origin(request, settings)
    body = await upload_bytes(request, 4096)
    try:
        credentials = Login.model_validate_json(body)
    except ValidationError:
        raise HTTPException(422, "Invalid admin request") from None
    now = int(time.time())
    bucket = now // LOGIN_WINDOW
    old_session = await authenticated(request)
    # Count attempts atomically across workers. This single-owner dashboard uses a shared limit.
    async with runtime.sessions.begin() as session:
        await session.execute(delete(AdminLoginWindow).where(AdminLoginWindow.bucket < bucket))
        attempts = await session.scalar(
            insert_for(await session.connection(), AdminLoginWindow)
            .values(bucket=bucket, attempts=1)
            .on_conflict_do_update(index_elements=["bucket"], set_={"attempts": AdminLoginWindow.attempts + 1})
            .returning(AdminLoginWindow.attempts)
        )
    if attempts > LOGIN_LIMIT:
        raise HTTPException(429, "Too many login attempts", headers={
            "Retry-After": str(LOGIN_WINDOW - now % LOGIN_WINDOW),
        })
    if not hmac.compare_digest(credentials.password.encode(), settings.admin_password.encode()):
        raise HTTPException(401, "Invalid password")
    token = secrets.token_hex(32)
    async with runtime.sessions.begin() as session:
        await session.execute(delete(AdminSession).where(
            (AdminSession.expires <= now) | (AdminSession.digest == old_session)
        ))
        session.add(AdminSession(digest=sha256(token.encode()).hexdigest(), expires=now + SESSION_TTL))
    response.set_cookie(COOKIE, f"{token}.{signature(settings, token)}", max_age=SESSION_TTL,
                        httponly=True, samesite="lax", secure=origin(settings).startswith("https://"),
                        path=COOKIE_PATH)
    return {"authenticated": True}


@router.post("/logout", status_code=204)
async def logout(request: Request):
    runtime = request.app.state.runtime
    verify_origin(request, runtime.settings)
    digest = await authenticated(request)
    if digest:
        async with runtime.sessions.begin() as session:
            await session.execute(delete(AdminSession).where(AdminSession.digest == digest))
    response = Response(status_code=204)
    response.delete_cookie(COOKIE, path=COOKIE_PATH, httponly=True, samesite="lax",
                           secure=origin(runtime.settings).startswith("https://"))
    return response


@router.put("/content")
async def save_content(request: Request, runtime=Depends(require_admin)):
    data = await upload_bytes(request, 256_000)
    try:
        body = Save.model_validate_json(data)
        content = Content.validated(body.content.model_dump())
    except ValueError:
        raise HTTPException(422, "Invalid profile content") from None
    async with runtime.sessions.begin() as session:
        row = await session.scalar(update(PortfolioContent).where(
            PortfolioContent.id == 1, PortfolioContent.revision == body.revision,
        ).values(content=content, revision=body.revision + 1).returning(PortfolioContent))
        if row is None:
            raise HTTPException(409, "Content changed. Reload before saving.")
        result = await content_payload(session, row)
        event.listen(session.sync_session, "after_commit",
                     lambda _: runtime.chat_cache.content.invalidate(1), once=True)
    return result


@router.post("/assets/{key}")
async def upload_asset(key: AssetKey, request: Request, runtime=Depends(require_admin)):
    data = await upload_bytes(request, IMAGE_LIMIT if key == "portrait" else PDF_LIMIT)
    media_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    kind, clean = await run_in_threadpool(validate_upload, key, media_type, data)
    async with runtime.sessions.begin() as session:
        etag = await store_asset(session, key, kind, clean)
    return {"key": key, "etag": etag}


@router.get("/contact-notes")
async def notes(before: Annotated[int | None, Query(gt=0)] = None, runtime=Depends(require_admin)):
    query = select(Contact).order_by(Contact.id.desc()).limit(26)
    if before is not None:
        query = query.where(Contact.id < before)
    async with runtime.sessions() as session:
        rows = (await session.scalars(query)).all()
        return {"items": [
            dict(id=row.id, name=row.name, contact=row.contact, email=row.email, company=row.company, message=row.message, created_at=row.created_at)
            for row in rows[:25]
        ], "next": rows[24].id if len(rows) > 25 else None}


@router.delete("/contact-notes/{note_id}", status_code=204)
async def delete_note(note_id: int, runtime=Depends(require_admin)):
    async with runtime.sessions.begin() as session:
        removed = await session.scalar(delete(Contact).where(Contact.id == note_id).returning(Contact.id))
        if removed is None:
            raise HTTPException(404, "Note unavailable")
