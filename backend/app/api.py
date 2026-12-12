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

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from google import genai
from groq import AsyncGroq
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from qdrant_client import AsyncQdrantClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker

from . import admin, assistant
from .portfolio import public_router, seed_content
from .config import Settings
from .db import Base, Contact, Project, database_engine
from .sync import github_client, synchronize
from .chat_cache import ChatCache
from .chat_timing import ChatTiming


class Note(BaseModel):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)
    ]
    contact: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)
    ]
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


# Match a single bare mailbox, including plus-addressing and multi-label domains.
ATOM = r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+"
DOMAIN_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
EMAIL_ADDRESS = re.compile(rf"{ATOM}(?:\.{ATOM})*@{DOMAIN_LABEL}(?:\.{DOMAIN_LABEL})+")


def notify(settings, note):
    try:
        mail = EmailMessage()
        mail["From"] = formataddr(("MiniMe Portfolio", settings.smtp_from or settings.smtp_user))
        mail["To"] = settings.smtp_to
        name = " ".join(note.name.splitlines())
        contact = " ".join(note.contact.splitlines())
        mail["Subject"] = f"[MiniMe Portfolio] New message from {name} ({contact})"
        if EMAIL_ADDRESS.fullmatch(note.contact):
            mail["Reply-To"] = note.contact
        mail.set_content(f"Name: {note.name}\nContact: {note.contact}\n\n{note.message}")
        mail.add_alternative(
            f"""<div style="max-width:560px;padding:24px;border:1px solid #d5dae0;border-radius:12px;font-family:Arial,sans-serif">
<p style="color:#36567a">MiniMe Portfolio</p>
<h2>New contact message</h2>
<p><strong>Name</strong><br>{escape(note.name)}</p>
<p><strong>Contact</strong><br>{escape(note.contact)}</p>
<p><strong>Message</strong><br>{"<br>".join(escape(note.message).splitlines())}</p>
</div>""", subtype="html",
        )
        transport = smtplib.SMTP_SSL if settings.smtp_port == 465 else smtplib.SMTP
        with transport(settings.smtp_host, settings.smtp_port, timeout=15) as server:
            if settings.smtp_port != 465:
                server.starttls()
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(mail)
    except Exception:
        logging.getLogger(__name__).warning("Contact alert delivery failed")


def create_app(settings=None):
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        engine = database_engine(settings.database_url)
        try:
            async with engine.begin() as connection:
                await connection.execute(text("SELECT pg_advisory_xact_lock(704216312)"))
                await connection.run_sync(Base.metadata.create_all)
                await seed_content(connection)
                await connection.execute(text("ALTER TABLE featured_projects ADD COLUMN IF NOT EXISTS cover_image_url TEXT"))
            async with AsyncExitStack() as stack:
                qdrant = AsyncQdrantClient(
                    url=settings.qdrant_url, api_key=settings.qdrant_api_key
                )
                stack.push_async_callback(qdrant.close)
                groq = await stack.enter_async_context(
                    AsyncGroq(api_key=settings.groq_api_key, max_retries=0, timeout=8.0)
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
                        "summary_en", "summary_fr", "start_date", "stack", "domain",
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
            session.add(Contact(**note.model_dump()))
        if settings.smtp_host and (settings.smtp_from or settings.smtp_user) and settings.smtp_to:
            tasks.add_task(notify, settings, note)
        return {"mode": "live"}

    @app.post("/assistant/stream")
    async def stream(question: Question):
        runtime = app.state.runtime
        timing = ChatTiming()
        sources = []
        tokens = assistant.reply(
            runtime, question.message, question.language, sources,
            history=[turn.model_dump() for turn in question.history], timing=timing, pace=question.pace,
        )
        try:
            first = await anext(tokens)
        except asyncio.CancelledError:
            timing.log("cancelled")
            raise
        except Exception:
            timing.log("failed")
            raise HTTPException(502, "Assistant unavailable") from None
        timing.first_token()

        async def events():
            def line(data):
                return json.dumps(data, ensure_ascii=False) + "\n"

            outcome = "cancelled"
            try:
                yield line({"type": "token", "text": first})
                async for token in tokens:
                    yield line({"type": "token", "text": token})
                yield line({"type": "sources", "sources": sources})
                outcome = "complete"
            except Exception:
                outcome = "failed"
                return  # Missing terminal sources signals interruption to the drawer.
            finally:
                try:
                    await tokens.aclose()
                finally:
                    timing.log(outcome)

        return StreamingResponse(events(), media_type="application/x-ndjson", headers={
            "Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no",
        })

    return app
