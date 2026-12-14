import ssl
from typing import Any

from sqlalchemy import JSON, BigInteger, LargeBinary, Text, String, func, DateTime
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from datetime import datetime


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "featured_projects"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    owner: Mapped[str] = mapped_column(index=True)
    featured_order: Mapped[int]
    cover_image_url: Mapped[str | None] = mapped_column(Text)
    revision: Mapped[str]
    card: Mapped[dict[str, Any]] = mapped_column(JSON)
    manifest: Mapped[dict[str, Any]] = mapped_column(JSON)


class Contact(Base):
    __tablename__ = "contact_notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    contact: Mapped[str] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(120))
    company: Mapped[str | None] = mapped_column(String(120))
    message: Mapped[str] = mapped_column(String(1200))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class PortfolioContent(Base):
    __tablename__ = "portfolio_content"
    id: Mapped[int] = mapped_column(primary_key=True)
    revision: Mapped[int]
    content: Mapped[dict[str, Any]] = mapped_column(JSON)


class PortfolioAsset(Base):
    __tablename__ = "portfolio_assets"
    key: Mapped[str] = mapped_column(String(12), primary_key=True)
    content_type: Mapped[str]
    data: Mapped[bytes] = mapped_column("bytes", LargeBinary)
    etag: Mapped[str]
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AdminSession(Base):
    __tablename__ = "admin_sessions"
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires: Mapped[int] = mapped_column(BigInteger, index=True)


class AdminLoginWindow(Base):
    __tablename__ = "admin_login_windows"
    bucket: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    attempts: Mapped[int]


def database_engine(dsn):
    url = make_url(dsn.replace("postgresql+asyncpg:://", "postgresql+asyncpg://", 1))
    query = dict(url.query)
    mode = query.pop("sslmode", query.pop("ssl", None))
    query.pop("channel_binding", None)  # libpq option, unsupported by asyncpg
    options = (
        {"ssl": ssl.create_default_context()} if mode and mode != "disable" else {}
    )
    return create_async_engine(
        url.set(drivername="postgresql+asyncpg", query=query),
        connect_args=options,
        hide_parameters=True,
        pool_pre_ping=True,
    )
