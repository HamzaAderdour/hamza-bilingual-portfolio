import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app import assistant, chat_cache
from app.chat_cache import AsyncCache, ChatCache
from app.chat_timing import ChatTiming


async def test_ttl_expires_and_concurrent_misses_share_one_read(monkeypatch):
    clock = [0]
    monkeypatch.setattr(chat_cache, "monotonic", lambda: clock[0])
    cache = AsyncCache(maxsize=1, ttl=300)
    load = AsyncMock(side_effect=["initial", "refreshed"])
    assert await asyncio.gather(*(cache.get("key", load) for _ in range(5))) == ["initial"] * 5
    assert load.await_count == 1
    clock[0] = 299
    assert await cache.get("key", load) == "initial"
    clock[0] = 300
    assert await cache.get("key", load) == "refreshed"
    assert load.await_count == 2


async def test_invalidation_does_not_publish_an_in_flight_stale_read():
    cache = AsyncCache(maxsize=1, ttl=300)
    entered = asyncio.Event()
    release = asyncio.Event()

    async def old():
        entered.set()
        await release.wait()
        return "old"

    original = asyncio.create_task(cache.get("key", old))
    await entered.wait()
    cache.invalidate("key")
    fresh = AsyncMock(return_value="new")
    assert await cache.get("key", fresh) == "new"
    release.set()
    assert await original == "old"
    assert await cache.get("key", fresh) == "new"
    fresh.assert_awaited_once()


async def test_embedding_lru_uses_normalized_full_query_and_evicts_oldest(monkeypatch):
    embed = AsyncMock(return_value=[[0.5, 0.6]])
    monkeypatch.setattr(assistant, "embed", embed)
    runtime = SimpleNamespace(settings=SimpleNamespace(gemini_embedding_model="model"), chat_cache=ChatCache())
    assert await assistant.query_embedding(runtime, "  Cafe\u0301\r\nQuestion  ") == (0.5, 0.6)
    assert await assistant.query_embedding(runtime, "Café\nQuestion") == (0.5, 0.6)
    embed.assert_awaited_once_with(runtime, ["Café\nQuestion"], "RETRIEVAL_QUERY")

    for index in range(127):
        await assistant.query_embedding(runtime, f"topic {index}\nQuestion")
    assert embed.await_count == 128
    await assistant.query_embedding(runtime, "Café\nQuestion")  # Move the original to the newest slot.
    await assistant.query_embedding(runtime, "new topic\nQuestion")
    assert embed.await_count == 129
    await assistant.query_embedding(runtime, "Café\nQuestion")
    assert embed.await_count == 129
    await assistant.query_embedding(runtime, "topic 0\nQuestion")
    assert embed.await_count == 130


@pytest.mark.parametrize("qdrant_fails", [False, True])
async def test_retrieval_overlaps_embedding_and_neon_then_filters_active_versions(monkeypatch, qdrant_fails):
    project_started = asyncio.Event()
    embedding_started = asyncio.Event()
    row = SimpleNamespace(
        id=4, revision="committed", card={"name": "Example", "repositoryUrl": "https://example.org"},
        manifest={"category": "internship"},
    )

    async def projects(_runtime, owner):
        assert owner == "test"
        project_started.set()
        await embedding_started.wait()
        return [row]

    async def embed(_runtime, query):
        assert query == "Explain the pipeline"
        embedding_started.set()
        await project_started.wait()
        return (0.1, 0.2)

    payload = {"name": "Example", "heading": "Pipeline", "text": "README excerpt", "url": "https://example.org"}
    qdrant = AsyncMock(
        return_value=SimpleNamespace(points=[SimpleNamespace(payload=payload)]),
        side_effect=RuntimeError("test failure") if qdrant_fails else None,
    )
    runtime = SimpleNamespace(settings=SimpleNamespace(github_username="Test"), chat_cache=ChatCache(),
                              qdrant=SimpleNamespace(query_points=qdrant))
    monkeypatch.setattr(assistant, "featured_context", projects)
    monkeypatch.setattr(assistant, "query_embedding", embed)
    timing = ChatTiming()
    async with asyncio.timeout(2):
        context, sources = await assistant.evidence(runtime, "Explain the pipeline", "en", timing=timing)
    request = qdrant.await_args.kwargs
    assert request["limit"] == 5
    assert request["query_filter"].must[0].match.any == ["4:committed"]
    assert sources["P4"]["href"] == "https://example.org"
    assert any(item.get("category") == "internship" for item in json.loads(context))
    assert ("README excerpt" in context) is not qdrant_fails
    assert min(timing.context_ms, timing.embed_ms, timing.qdrant_ms) > 0
