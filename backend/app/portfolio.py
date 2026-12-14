import json
from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request, Response
from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, TypeAdapter, field_validator, model_validator
from pypdf import PdfReader
from sqlalchemy import case, exists, func, select, update
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from starlette.concurrency import run_in_threadpool

from .db import PortfolioAsset, PortfolioContent

PDF_LIMIT = 4_000_000
IMAGE_LIMIT = 3_000_000
AssetKey = Literal["cv_fr", "cv_en", "portrait"]
PORTRAIT_WEB = "portrait_web"
PORTRAIT_PREVIEW = "portrait_lq"
PUBLIC_KEYS = ("cv_fr", "cv_en", "portrait")
PUBLIC_METADATA_KEYS = (*PUBLIC_KEYS, PORTRAIT_WEB, PORTRAIT_PREVIEW)
IMMUTABLE = "public, max-age=31536000, immutable"
ICON_CATALOG = json.loads(Path(__file__).with_name("skill-icons.json").read_text())
ICON_KEYS = frozenset(icon["key"] for group in ICON_CATALOG for icon in group["icons"])
SkillCategory = Literal["data", "ai", "full-stack", "platforms"]
SKILL_CATEGORIES = json.loads(Path(__file__).with_name("skill-categories.json").read_text())
CATEGORY_BY_ICON = {
    icon: category for category, item in SKILL_CATEGORIES.items() for icon in item["icons"]
}
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=800)]
Email = Annotated[str, StringConstraints(
    max_length=254, pattern=r"^[^\s@:/?&#%]+@[^\s@:/?&#%]+\.[^\s@:/?&#%]+$",
)]
Phone = Annotated[str, StringConstraints(max_length=35, pattern=r"^[+0-9() .-]*$")]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Bio(StrictModel):
    headline: Short
    introduction: Description
    availability: Short
    subheadline: Short


class Degree(StrictModel):
    period: Short
    school: Short
    name: Short


class LocalBio(StrictModel):
    en: Bio
    fr: Bio


class LocalDegree(StrictModel):
    en: Degree
    fr: Degree


class Skill(StrictModel):
    name: Short
    category: SkillCategory
    icon: str
    color: Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
    en: Description
    fr: Description


    @model_validator(mode="before")
    @classmethod
    def legacy_category(cls, value):
        if isinstance(value, dict) and "category" not in value:
            return {**value, "category": CATEGORY_BY_ICON.get(str(value.get("icon")), "full-stack")}
        return value

    @field_validator("icon")
    @classmethod
    def known_icon(cls, value):
        if value not in ICON_KEYS:
            raise ValueError("Unknown skill icon")
        return value


class SpokenLanguage(StrictModel):
    id: Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")]
    name_fr: Short
    name_en: Short
    level_fr: Short
    level_en: Short


class Content(StrictModel):
    email: Email | Literal[""]
    phone: Phone
    linkedinUrl: Annotated[str, StringConstraints(max_length=500)]
    skills: list[Skill] = Field(max_length=40)
    education: list[LocalDegree] = Field(max_length=20)
    bio: LocalBio
    languages: list[SpokenLanguage] = Field(max_length=20)

    @field_validator("languages")
    @classmethod
    def unique_language_ids(cls, entries):
        if len({entry.id for entry in entries}) != len(entries):
            raise ValueError("Language IDs must be unique")
        return entries

    @classmethod
    def validated(cls, value):
        content = cls.model_validate(value)
        if content.linkedinUrl:
            url = TypeAdapter(HttpUrl).validate_python(content.linkedinUrl)
            if url.username or url.password:
                raise ValueError("Contact URL cannot include credentials")
        return content.model_dump()


DEFAULTS = Content.validated(json.loads(Path(__file__).with_name("portfolio-defaults.json").read_text()))


def insert_for(connection, table):
    insert = sqlite_insert if connection.dialect.name == "sqlite" else postgres_insert
    return insert(table)


async def seed_content(connection):
    await connection.execute(insert_for(connection, PortfolioContent).values(
        id=1, revision=1, content=DEFAULTS,
    ).on_conflict_do_nothing(index_elements=["id"]))

    table = PortfolioContent.__table__
    row = (await connection.execute(
        select(table.c.content, table.c.revision).where(table.c.id == 1).with_for_update()
    )).one()
    content = refreshed_defaults(row.content)
    if content != row.content:
        await connection.execute(update(table).where(table.c.id == 1).values(
            content=content, revision=row.revision + 1,
        ))


def refreshed_defaults(existing):
    content = deepcopy(existing)
    content.setdefault("languages", DEFAULTS["languages"])
    old_bio = {
        "en": {
            "availability": "Jan/Feb 2027 — 6-Month PFE",
            "introduction": "I design dependable data platforms and practical AI systems — from real-time pipelines to decision-ready tools.",
        },
        "fr": {
            "availability": "Janv./févr. 2027 — PFE de 6 mois",
            "introduction": "Je conçois des plateformes data fiables et des systèmes d’IA pragmatiques — des flux temps réel aux outils d’aide à la décision.",
            "subheadline": "Data Engineering, IA et EPM",
        },
    }
    for locale, shipped_fields in old_bio.items():
        for field, old in shipped_fields.items():
            if content["bio"][locale][field] == old:
                content["bio"][locale][field] = DEFAULTS["bio"][locale][field]

    old_degrees = (
        {
            "en": {"period": "2024 – Present", "school": "FST El Mohammedia",
                   "name": "Engineering cycle in Data Science and Computer Science"},
            "fr": {"period": "2024 – Présent", "school": "FST El Mohammedia",
                   "name": "Cycle ingénieur en science des données et informatique"},
        },
        {"en": {"name": "Bachelor’s in Science and Computer Techniques", "school": "FST Béni Mellal"}},
    )
    for degree in content["education"]:
        for shipped, refreshed in zip(old_degrees, DEFAULTS["education"]):
            for locale, fields in shipped.items():
                current = degree[locale]
                if current["school"] not in {fields["school"], refreshed[locale]["school"]}:
                    continue
                if current["name"] not in {fields["name"], refreshed[locale]["name"]}:
                    if current["school"] == "FST El Mohammedia":
                        current["school"] = "FST Mohammedia"
                    continue
                for field, old in fields.items():
                    if current[field] == old:
                        current[field] = refreshed[locale][field]

    old_descriptions = {
        "qdrant": "Recherche vectorielle pour la génération augmentée par récupération.",
        "apachekafka": "Diffusion d’événements et ingestion temps réel.",
    }
    defaults_by_icon = {skill["icon"]: skill for skill in DEFAULTS["skills"]}
    skills = content["skills"]
    legacy_skills = all("category" not in skill for skill in skills)
    for skill in skills:
        skill.setdefault("category", CATEGORY_BY_ICON.get(skill["icon"], "full-stack"))
        if skill["fr"] == old_descriptions.get(skill["icon"]):
            skill["fr"] = defaults_by_icon[skill["icon"]]["fr"]
    prior_icons = (
        "anaplan", "qdrant", "python", "apachekafka", "apacheairflow", "postgresql",
        "googlegemini", "fastapi", "typescript", "react", "docker",
    )
    if legacy_skills and skills == [defaults_by_icon[icon] for icon in prior_icons]:
        content["skills"] = DEFAULTS["skills"]
    return content


async def current_content(runtime):
    async def load():
        async with runtime.sessions() as session:
            return (await session.get(PortfolioContent, 1)).content

    return await runtime.chat_cache.content.get(1, load)


async def content_payload(session, row=None):
    metadata = (
        PortfolioAsset.key,
        PortfolioAsset.etag,
        case((PortfolioAsset.key == PORTRAIT_PREVIEW, PortfolioAsset.data)),
    )
    allowed = PortfolioAsset.key.in_(PUBLIC_METADATA_KEYS)
    if row is None:
        records = (await session.execute(
            select(PortfolioContent, *metadata).outerjoin(PortfolioAsset, allowed)
            .where(PortfolioContent.id == 1)
        )).all()
        row = records[0][0]
        assets = [record[1:] for record in records]
    else:
        assets = (await session.execute(select(*metadata).where(allowed))).all()

    tags = {key: tag for key, tag, _ in assets if key in PUBLIC_KEYS}
    preview = None
    for key, tag, data in assets:
        if key == PORTRAIT_WEB:
            tags["portrait"] = tag
        elif key == PORTRAIT_PREVIEW and data:
            preview = b64encode(data).decode("ascii")
    payload = {"content": row.content, "revision": row.revision, "assets": tags}
    if preview is not None:
        payload["portraitPreview"] = preview
    return payload


async def upload_bytes(request, limit):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > limit:
            raise HTTPException(413, "File too large")
        data.extend(chunk)
    return bytes(data)


def validate_upload(key, content_type, data):
    if key != "portrait" and content_type == "application/pdf":
        try:
            if not data.startswith(b"%PDF-"):
                raise ValueError
            reader = PdfReader(BytesIO(data), strict=True)
            if reader.is_encrypted or not 1 <= len(reader.pages) <= 100:
                raise ValueError
            return content_type, data
        except Exception:
            raise HTTPException(422, "Upload a readable, unencrypted PDF") from None

    formats = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
    if key != "portrait" or content_type not in formats:
        raise HTTPException(415, "Unsupported file type")
    try:
        with Image.open(BytesIO(data), formats=[formats[content_type]]) as image:
            if max(image.size) > 4096 or image.width * image.height > 12_000_000 or image.is_animated:
                raise ValueError
            rgb = ImageOps.exif_transpose(image).convert("RGB")
            rgb.info.clear()
            rgb.thumbnail((1800, 1800))
            target = BytesIO()
            rgb.save(target, "WEBP", quality=88)
            return "image/webp", target.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "Upload a readable JPEG, PNG, or WebP portrait") from None


def portrait_variants(data):
    with Image.open(BytesIO(data), formats=["WEBP"]) as image:
        variants = {}
        for key, size, quality in (
            (PORTRAIT_WEB, (900, 1200), 85), (PORTRAIT_PREVIEW, (160, 220), 70),
        ):
            resized = image.copy()
            resized.thumbnail(size, Image.Resampling.LANCZOS)
            destination = BytesIO()
            resized.save(destination, "WEBP", quality=quality)
            variants[key] = destination.getvalue()
        return variants


async def write_assets(connection, kind, assets):
    table = PortfolioAsset.__table__
    rows = [
        {"key": key, "content_type": kind, "bytes": data, "etag": sha256(data).hexdigest()}
        for key, data in assets.items()
    ]
    statement = insert_for(connection, table).values(rows)
    await connection.execute(statement.on_conflict_do_update(
        index_elements=["key"], set_={
            "content_type": statement.excluded.content_type, "bytes": statement.excluded.bytes,
            "etag": statement.excluded.etag, "updated_at": func.now(),
        },
    ))
    return {row["key"]: row["etag"] for row in rows}


async def store_asset(session, key, kind, data):
    assets = {key: data}
    if key == "portrait":
        assets.update(await run_in_threadpool(portrait_variants, data))
    tags = await write_assets(await session.connection(), kind, assets)
    return tags[PORTRAIT_WEB if key == "portrait" else key]


async def seed_portrait(connection):
    table = PortfolioAsset.__table__
    data = await connection.scalar(
        select(table.c["bytes"]).where(
            table.c.key == "portrait",
            ~exists(select(1).where(table.alias("variant").c.key == PORTRAIT_WEB)),
        ).with_for_update()
    )
    if data is not None:
        try:
            variants = await run_in_threadpool(portrait_variants, data)
        except (OSError, ValueError, Image.DecompressionBombError):
            return  # Keep serving the stored image if a legacy upload cannot be decoded.
        await write_assets(connection, "image/webp", variants)


public_router = APIRouter()


@public_router.get("/portfolio/content")
async def read_content(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    async with request.app.state.runtime.sessions() as session:
        return await content_payload(session)


async def asset_response(request, key, download=None):
    async with request.app.state.runtime.sessions() as session:
        if key == "portrait":
            asset = await session.scalar(select(PortfolioAsset)
                .where(PortfolioAsset.key.in_(("portrait", PORTRAIT_WEB)))
                .order_by(PortfolioAsset.key.desc()).limit(1))
        else:
            asset = await session.get(PortfolioAsset, key)
    if asset is None:
        raise HTTPException(404, "Asset unavailable", headers={"Cache-Control": "no-store"})
    tag = f'"{asset.etag}"'
    headers = {
        "Cache-Control": "public, max-age=0, must-revalidate",
        "ETag": tag,
        "X-Content-Type-Options": "nosniff",
    }
    version = request.query_params.get("v")
    if key == "portrait" and version is not None:
        if version == asset.etag:
            headers["Cache-Control"] = IMMUTABLE
            headers["Vercel-CDN-Cache-Control"] = "public, max-age=31536000"
        else:
            headers["Cache-Control"] = "no-store"
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{download}"'
    tags = request.headers.get("if-none-match", "").split(",")
    if any(item.strip().removeprefix("W/") in {tag, "*"} for item in tags):
        return Response(status_code=304, headers=headers)
    return Response(asset.data, media_type=asset.content_type, headers=headers)


@public_router.get("/assets/cv/{lang}")
async def download_cv(lang: Literal["en", "fr"], request: Request):
    return await asset_response(request, f"cv_{lang}", f"CV_{lang.upper()}.pdf")


@public_router.get("/assets/portrait")
async def portrait(request: Request):
    return await asset_response(request, "portrait")
