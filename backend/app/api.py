import asyncio
import hmac
import json
import logging
import smtplib
import re
from html import escape
from email.utils import formataddr
from contextlib import asynccontextmanager, AsyncExitStack
from email.message import EmailMessage
from types import SimpleNamespace
from typing import Annotated, Literal

import httpx
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from google import genai
from groq import AsyncGroq
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator, field_validator
from qdrant_client import AsyncQdrantClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker

from . import admin, assistant
from .portfolio import public_router, seed_content, seed_portrait
from .config import Settings
from .db import Base, Contact, Project, database_engine
from .sync import github_client, synchronize
from .chat_cache import ChatCache
from .chat_language import reply_language
from .chat_timing import ChatTiming

CHAT_START_SECONDS = 17
CHAT_STREAM_SECONDS = 28
CHAT_HEARTBEAT_SECONDS = 3


# Match a single bare mailbox, including plus-addressing and multi-label domains.
ATOM = r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+"
DOMAIN_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
EMAIL_ADDRESS = re.compile(rf"{ATOM}(?:\.{ATOM})*@{DOMAIN_LABEL}(?:\.{DOMAIN_LABEL})+")


class Note(BaseModel):
    @model_validator(mode="before")
    @classmethod
    def legacy_email(cls, value):
        if isinstance(value, dict) and "email" not in value and "contact" in value:
            return {**value, "email": value["contact"]}
        return value

    @field_validator("email")
    @classmethod
    def valid_email(cls, value):
        if not EMAIL_ADDRESS.fullmatch(value) or len(value.split("@", 1)[0]) > 64:
            raise ValueError("Enter a valid email address")
        return value

    @field_validator("company")
    @classmethod
    def optional_company(cls, value):
        return value or None

    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)
    ]
    email: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)
    ]
    company: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=10, max_length=1200)
    ]


class ChatTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]


class Question(BaseModel):
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ]
    language: Literal["fr", "en"]
    history: list[ChatTurn] = Field(default_factory=list, max_length=6)
    pace: bool = True
    language_mode: Literal["auto", "ui"] = "auto"
    stream_version: Literal[1, 2] = 1


RESEND_ERROR_NAMES = {
    "validation_error", "missing_api_key", "invalid_api_key", "restricted_api_key",
    "rate_limit_exceeded", "daily_quota_exceeded", "monthly_quota_exceeded",
    "invalid_from_address", "invalid_to_address", "invalid_reply_to",
    "missing_required_field", "internal_server_error", "application_error",
}


def send_resend(settings, recipients, subject, plain, html, reply_to):
    payload = {
        "from": settings.resend_from_email,
        "to": [address.strip() for address in recipients.split(",") if address.strip()],
        "subject": subject, "text": plain, "html": html,
    }
    if reply_to:
        payload["reply_to"] = reply_to
    response = httpx.post(
        "https://api.resend.com/emails",
        headers={"Authorization": f"Bearer {settings.resend_api_key}"},
        json=payload, timeout=15.0,
    )
    if not response.is_success:
        # Provider error messages can echo the submitted addresses or alert body.
        try:
            error = response.json()
        except ValueError:
            error = {}
        name = error.get("name") if isinstance(error, dict) else None
        logging.getLogger(__name__).warning(
            "Resend contact alert failed: HTTP %d (%s)",
            response.status_code,
            name if isinstance(name, str) and name in RESEND_ERROR_NAMES else "unknown_error",
        )


def notify(settings, note):
    provider = "Resend" if settings.resend_api_key else "SMTP"
    try:
        recipient = settings.contact_notify_to or settings.smtp_to
        name = " ".join(note.name.splitlines())
        subject = f"[MiniMe Portfolio] New message from {name} ({note.email})"
        reply_to = note.email
        company_text = f"Company: {note.company}\n" if note.company else ""
        company_html = f"<p><strong>Company</strong><br>{escape(note.company)}</p>" if note.company else ""
        plain = f"Name: {note.name}\nEmail: {note.email}\n{company_text}\n{note.message}"
        html = f"""<div style="max-width:560px;padding:24px;border:1px solid #d5dae0;border-radius:12px;font-family:Arial,sans-serif">
<p style="color:#36567a">MiniMe Portfolio</p>
<h2>New contact message</h2>
<p><strong>Name</strong><br>{escape(note.name)}</p>
<p><strong>Email</strong><br>{escape(note.email)}</p>
{company_html}
<p><strong>Message</strong><br>{"<br>".join(escape(note.message).splitlines())}</p>
</div>"""
        if settings.resend_api_key:
            send_resend(settings, recipient, subject, plain, html, reply_to)
            return

        mail = EmailMessage()
        mail["From"] = formataddr(("MiniMe Portfolio", settings.smtp_from or settings.smtp_user))
        mail["To"] = recipient
        mail["Subject"] = subject
        mail["Reply-To"] = reply_to
        mail.set_content(plain)
        mail.add_alternative(html, subtype="html")
        transport = smtplib.SMTP_SSL if settings.smtp_port == 465 else smtplib.SMTP
        with transport(settings.smtp_host, settings.smtp_port, timeout=15) as server:
            if settings.smtp_port != 465:
                server.starttls()
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(mail)
    except Exception as exc:
        logging.getLogger(__name__).warning("%s contact alert failed (%s)", provider, type(exc).__name__)


async def migrate_contact_notes(connection):
    await connection.execute(text(
        "ALTER TABLE contact_notes ADD COLUMN IF NOT EXISTS email VARCHAR(120), "
        "ADD COLUMN IF NOT EXISTS company VARCHAR(120)"
    ))
    await connection.execute(
        text(
            "UPDATE contact_notes SET email = btrim(contact) "
            "WHERE email IS NULL AND btrim(contact) ~ :mailbox "
            "AND length(split_part(btrim(contact), '@', 1)) <= 64"
        ),
        {"mailbox": f"^{EMAIL_ADDRESS.pattern}$"},
    )


def create_app(settings=None):
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        engine = database_engine(settings.database_url)
        try:
            async with engine.begin() as connection:
                await connection.execute(text("SELECT pg_advisory_xact_lock(704216312)"))
                await connection.run_sync(Base.metadata.create_all)
                await migrate_contact_notes(connection)
                await seed_content(connection)
                await seed_portrait(connection)
                await connection.execute(text("ALTER TABLE featured_projects ADD COLUMN IF NOT EXISTS cover_image_url TEXT"))
            async with AsyncExitStack() as stack:
                qdrant = AsyncQdrantClient(
                    url=settings.qdrant_url, api_key=settings.qdrant_api_key
                )
                stack.push_async_callback(qdrant.close)
                groq = await stack.enter_async_context(
                    AsyncGroq(api_key=settings.groq_api_key, max_retries=0, timeout=35.0)
                )
                gemini = await stack.enter_async_context(
                    genai.Client(api_key=settings.gemini_api_key).aio
                )
                github = await stack.enter_async_context(github_client(settings))
                chat_cache = ChatCache()
                stack.push_async_callback(chat_cache.close)
                app.state.runtime = SimpleNamespace(
                    settings=settings,
                    sessions=async_sessionmaker(engine),
                    qdrant=qdrant,
                    groq=groq,
                    groq_cooldown=assistant.GroqCooldown(),
                    groq_backup_cooldown=assistant.GroqCooldown(),
                    gemini=gemini,
                    github=github,
                    chat_cache=chat_cache,
                )
                yield
        finally:
            await engine.dispose()

    app = FastAPI(lifespan=lifespan)
    app.include_router(public_router)
    app.include_router(admin.router)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        if request.url.path == "/contact-notes":
            return JSONResponse({"detail": "Invalid contact details"}, status_code=422)
        if request.url.path.startswith("/admin/"):
            return JSONResponse({"detail": "Invalid admin request"}, status_code=422)
        return await request_validation_exception_handler(request, exc)

    @app.middleware("http")
    async def admin_cache(request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/admin/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Accept"],
    )

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/projects/featured")
    async def featured(username: str = settings.github_username):
        async with app.state.runtime.sessions() as session:
            rows = await session.execute(
                select(Project.card, Project.cover_image_url, Project.manifest)
                .where(Project.owner == username.lower()).order_by(Project.featured_order)
            )
            return [
                card | {"coverImageUrl": cover} | {
                    key: manifest[key]
                    for key in (
                        "category", "display_title", "title_en", "title_fr", "organization",
                        "location_en", "location_fr", "role_en", "role_fr", "period_en", "period_fr",
                        "summary_en", "summary_fr", "start_date", "stack", "domain", "domain_fr",
                    )
                    if manifest.get(key) is not None
                }
                for card, cover, manifest in rows
            ]

    @app.post("/admin/sync-github")
    async def sync(request: Request, x_admin_token: Annotated[str, Header()] = ""):
        if not x_admin_token or not hmac.compare_digest(
            x_admin_token.encode(), settings.admin_sync_token.encode()
        ):
            await admin.require_admin(request)
        try:
            return await synchronize(app.state.runtime)
        except BlockingIOError:
            raise HTTPException(409, "Sync already running") from None
        except Exception as exc:
            logging.getLogger(__name__).error("Sync failed (%s)", type(exc).__name__)
            raise HTTPException(502, "Portfolio sync failed") from None

    @app.post("/contact-notes", status_code=201)
    async def contact(note: Note, tasks: BackgroundTasks):
        async with app.state.runtime.sessions.begin() as session:
            session.add(Contact(contact=note.email, **note.model_dump()))
        smtp_ready = settings.smtp_host and (settings.smtp_from or settings.smtp_user)
        if (settings.contact_notify_to or settings.smtp_to) and (settings.resend_api_key or smtp_ready):
            tasks.add_task(notify, settings, note)
        return {"mode": "live"}

    @app.post("/assistant/stream")
    async def stream(question: Question):
        runtime = app.state.runtime
        timing = ChatTiming()
        sources = []
        enhanced = question.stream_version == 2
        locked = question.language_mode == "ui"
        language = reply_language(question.message, question.language, lock=locked)
        tokens = assistant.reply(
            runtime, question.message, language, sources,
            history=[turn.model_dump() for turn in question.history], timing=timing, pace=question.pace,
            **({"lock_language": True} if locked or enhanced else {}),
        )
        first = None
        if not enhanced:
            try:
                first = await asyncio.wait_for(anext(tokens), timeout=CHAT_START_SECONDS)
            except asyncio.CancelledError:
                timing.log("cancelled")
                raise
            except Exception as exc:
                timing.record_failure("request", type(exc).__name__)
                timing.log("failed")
                raise HTTPException(502, "Assistant unavailable") from None

        async def events():
            def line(data):
                return json.dumps(data, ensure_ascii=False) + "\n"

            loop = asyncio.get_running_loop()
            deadline = loop.time() + CHAT_START_SECONDS
            pending = None
            outcome = "cancelled"
            token = first
            try:
                if enhanced:
                    yield line({"type": "start", "language": language})
                while True:
                    if token is not None:
                        if timing.ttft_ms is None:
                            timing.first_token()
                            deadline = loop.time() + CHAT_STREAM_SECONDS
                        yield line({"type": "token", "text": token})
                        token = None
                    remaining = deadline - loop.time()
                    if remaining <= 0:
                        raise TimeoutError
                    if pending is None:
                        pending = asyncio.create_task(anext(tokens, None))
                    done, _ = await asyncio.wait(
                        {pending}, timeout=min(CHAT_HEARTBEAT_SECONDS, remaining) if enhanced else remaining,
                    )
                    if not done:
                        if enhanced and loop.time() < deadline:
                            yield line({"type": "heartbeat"})
                        continue
                    token = pending.result()
                    pending = None
                    if token is None:
                        break
                outcome = "complete"
                yield line({"type": "sources", "sources": sources, **({"degraded": True} if enhanced and timing.degraded else {})})
            except Exception as exc:
                outcome = "failed"
                timing.record_failure("stream" if timing.ttft_ms is not None else "start", type(exc).__name__)
                if enhanced:
                    yield line({"type": "error", "code": "interrupted" if timing.ttft_ms is not None else "unavailable"})
            finally:
                try:
                    if pending is not None:
                        pending.cancel()
                        await asyncio.gather(pending, return_exceptions=True)
                    await tokens.aclose()
                finally:
                    timing.log(outcome)

        return StreamingResponse(events(), media_type="application/x-ndjson", headers={
            "Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no",
            "X-MiniMe-Request-ID": timing.request_id,
        })

    return app
