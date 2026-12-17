import base64
import re
import uuid
from urllib.parse import quote

import httpx
from google.genai import types
from pydantic import BaseModel, Field, HttpUrl
from qdrant_client import models as qm
from sqlalchemy import delete, event, select, text
from sqlalchemy.dialects.postgresql import insert

from .db import Project
from .stream_text import clean_extracted_prose

COLLECTION = "hamza_portfolio"
DIMENSIONS = 768


class Manifest(BaseModel):
    cover_image: str | None = None
    demo_url: HttpUrl | None = None
    title_en: str
    title_fr: str
    category: str
    display_title: str | None = None
    organization: str | None = None
    location_en: str | None = None
    location_fr: str | None = None
    role_en: str | None = None
    role_fr: str | None = None
    period_en: str | None = None
    period_fr: str | None = None
    summary_en: str | None = None
    summary_fr: str | None = None
    start_date: str | None = Field(default=None, pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")
    stack: list[str] = Field(default_factory=list)
    domain: str
    domain_fr: str | None = None
    metrics: list[str]
    featured_order: int = Field(ge=0)


def chunks(markdown):
    heading, lines, fence = "README", [], ""
    sections = []
    for line in clean_extracted_prose(markdown).splitlines():
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            value = marker[1]
            if not fence:
                fence = value
            elif value.startswith(fence) and not line[marker.end() :].strip():
                fence = ""
        title = re.match(r"^ {0,3}##\s+(.+)", line) if not fence else None
        if title:
            sections.append((heading, "\n".join(lines).strip()))
            heading, lines = title[1].strip(), []
        else:
            lines.append(line)
    sections.append((heading, "\n".join(lines).strip()))
    return [
        (heading, body[i : i + 3000])
        for heading, body in sections
        for i in range(0, len(body), 3000)
    ]


async def cover_url(client, repository, revision, explicit):
    candidates = [f"assets/cover.{ext}" for ext in ("webp", "png", "jpg")]
    if explicit:
        if any(part in {"", ".", ".."} for part in explicit.split("/")) or any(c in explicit for c in "\\:?#"):
            raise ValueError("Invalid repository cover path")
        candidates.insert(0, explicit)
    for path in dict.fromkeys(candidates):
        encoded = quote(path, safe="/")
        response = await client.get(f"/repos/{repository}/contents/{encoded}", params={"ref": revision})
        if response.status_code == 404:
            continue
        response.raise_for_status()
        data = response.json()
        if isinstance(data, dict) and data.get("type") == "file":
            return f"https://raw.githubusercontent.com/{repository}/{revision}/{encoded}"
    return None


def github_client(settings):
    headers = {"Accept": "application/vnd.github+json"}
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"
    return httpx.AsyncClient(
        base_url="https://api.github.com", headers=headers, timeout=30
    )


async def fetch_repositories(runtime):
    settings, client = runtime.settings, runtime.github

    async def get(path, **params):
        response = await client.get(path, params=params)
        response.raise_for_status()
        return response.json()

    records = []
    page = 1
    while True:
        repos = await get(
            f"/users/{settings.github_username}/repos", per_page=100, page=page
        )
        for repo in repos:
            if repo["private"] or "portfolio-featured" not in repo["topics"]:
                continue
            path = "/repos/" + repo["full_name"]
            sha = (await get(path + "/commits/" + repo["default_branch"]))["sha"]

            async def content(filename):
                data = await get(path + "/contents/" + filename, ref=sha)
                return base64.b64decode(data["content"]).decode("utf-8-sig")

            manifest = Manifest.model_validate_json(await content("portfolio.json"))
            sections = chunks(await content("README.md"))
            if not sections:
                raise ValueError("Empty featured README")
            card = dict(
                name=repo["name"],
                description=repo["description"] or manifest.domain,
                language=repo["language"],
                topics=repo["topics"],
                repositoryUrl=repo["html_url"],
                stars=repo["stargazers_count"],
                isSample=False,
            )
            if manifest.demo_url is not None:
                card["demoUrl"] = str(manifest.demo_url)
            elif "demo_url" not in manifest.model_fields_set and re.match(r"^https?://", repo["homepage"] or ""):
                card["demoUrl"] = repo["homepage"]
            row = dict(
                id=repo["id"],
                owner=settings.github_username.lower(),
                revision=sha,
                cover_image_url=await cover_url(client, repo["full_name"], sha, manifest.cover_image),
                featured_order=manifest.featured_order,
                manifest=manifest.model_dump(mode="json"),
                card=card,
            )
            records.append((row, sections))
        if len(repos) < 100:
            break
        page += 1
    orders = [row["featured_order"] for row, _ in records]
    if len(set(orders)) != len(orders):
        raise ValueError("Duplicate featured order")
    return records


async def embed(runtime, texts, task):
    result = await runtime.gemini.models.embed_content(
        model=runtime.settings.gemini_embedding_model,
        contents=texts,
        config=types.EmbedContentConfig(
            task_type=task, output_dimensionality=DIMENSIONS
        ),
    )
    return [embedding.values for embedding in result.embeddings]


def match(key, value):
    return qm.FieldCondition(key=key, match=qm.MatchValue(value=value))


def version(row):
    return f"{row['id']}:{row['revision']}"


async def synchronize(runtime):
    owner = runtime.settings.github_username.lower()
    async with runtime.sessions() as session, session.begin():
        if not await session.scalar(text("SELECT pg_try_advisory_xact_lock(72310842)")):
            raise BlockingIOError("Sync already running")
        records = await fetch_repositories(runtime)
        q = runtime.qdrant
        if not await q.collection_exists(COLLECTION):
            await q.create_collection(
                COLLECTION,
                vectors_config=qm.VectorParams(
                    size=DIMENSIONS, distance=qm.Distance.COSINE
                ),
            )
        params = (await q.get_collection(COLLECTION)).config.params.vectors
        if (
            not isinstance(params, qm.VectorParams)
            or params.size != DIMENSIONS
            or params.distance != qm.Distance.COSINE
        ):
            raise ValueError("Incompatible vector configuration")
        for key in ("owner", "version"):
            await q.create_payload_index(
                COLLECTION, key, qm.PayloadSchemaType.KEYWORD, wait=True
            )

        ids, count = [], 0
        for row, sections in records:
            ids.append(row["id"])
            for start in range(0, len(sections), 24):
                batch = sections[start : start + 24]
                vectors = await embed(
                    runtime,
                    [f"{row['card']['name']} · {h}\n{b}" for h, b in batch],
                    "RETRIEVAL_DOCUMENT",
                )
                points = [
                    qm.PointStruct(
                        id=str(
                            uuid.uuid5(
                                uuid.NAMESPACE_URL, f"{version(row)}:{start + i}"
                            )
                        ),
                        vector=vector,
                        payload=dict(
                            owner=owner,
                            version=version(row),
                            heading=h,
                            text=b,
                            url=row["card"]["repositoryUrl"],
                            name=row["card"]["name"],
                        ),
                    )
                    for i, ((h, b), vector) in enumerate(
                        zip(batch, vectors, strict=True)
                    )
                ]
                await q.upsert(COLLECTION, points, wait=True)
                count += len(points)
            statement = insert(Project).values(**row)
            await session.execute(
                statement.on_conflict_do_update(
                    index_elements=[Project.id],
                    set_={key: statement.excluded[key] for key in row if key != "id"},
                )
            )
        await session.execute(
            delete(Project).where(Project.owner == owner, Project.id.not_in(ids))
        )
        event.listen(session.sync_session, "after_commit",
                     lambda _: runtime.chat_cache.projects.invalidate(owner), once=True)
    # Reacquire the lock and read current versions before collecting stale staged points.
    async with runtime.sessions() as session, session.begin():
        await session.execute(text("SELECT pg_advisory_xact_lock(72310842)"))
        active = (
            await session.scalars(select(Project).where(Project.owner == owner))
        ).all()
        keep = [f"{p.id}:{p.revision}" for p in active]
        excluded = (
            [qm.FieldCondition(key="version", match=qm.MatchAny(any=keep))]
            if keep
            else []
        )
        await q.delete(
            COLLECTION,
            qm.Filter(must=[match("owner", owner)], must_not=excluded),
            wait=True,
        )
    return {"repositories": len(records), "chunks": count}
