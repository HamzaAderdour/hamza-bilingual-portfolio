import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
from groq import AsyncGroq

from app import assistant


async def test_sdk_429_fails_over_without_waiting_and_cooldown_skips_groq(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(assistant, "monotonic", lambda: clock[0])
    requests = []

    def limited(request):
        requests.append(request)
        return httpx.Response(429, headers={"Retry-After": "24"}, json={"error": {"message": "Limited"}})

    async def gemini_stream(**_request):
        async def events():
            yield SimpleNamespace(text="Gemini reply.")
        return events()

    gemini = AsyncMock(side_effect=gemini_stream)
    http = httpx.AsyncClient(transport=httpx.MockTransport(limited))
    async with AsyncGroq(api_key="test-key", http_client=http, max_retries=0, timeout=8.0) as groq:
        runtime = SimpleNamespace(
            groq=groq,
            groq_cooldown=assistant.GroqCooldown(),
            gemini=SimpleNamespace(models=SimpleNamespace(generate_content_stream=gemini)),
            settings=SimpleNamespace(groq_model="openai/gpt-oss-120b", gemini_model="gemini-3.5-flash"),
        )

        async def ask():
            async with asyncio.timeout(1):
                return "".join([text async for text in assistant.answer(runtime, "Question", "en", "[]")])

        assert await ask() == "Gemini reply."
        assert len(requests) == 1
        assert gemini.await_count == 1
        assert runtime.groq_cooldown.until == 124.0

        clock[0] = 123.9
        assert await ask() == "Gemini reply."
        assert len(requests) == 1
        assert gemini.await_count == 2

        clock[0] = 124.0
        assert await ask() == "Gemini reply."
        assert len(requests) == 2
        assert gemini.await_count == 3


def test_cooldown_uses_a_default_and_caps_server_retry_after(monkeypatch):
    monkeypatch.setattr(assistant, "monotonic", lambda: 100.0)
    default = assistant.GroqCooldown()
    default.record("not-a-valid-header")
    assert default.until == 115.0
    capped = assistant.GroqCooldown()
    capped.record("900")
    assert capped.until == 130.0


async def test_gemini_minimal_thinking_streams_visible_deltas_without_waiting():
    from google.genai import types
    from app.chat_timing import ChatTiming

    release = asyncio.Event()

    def delta(text, *, thought=False):
        return types.GenerateContentResponse(candidates=[
            types.Candidate(content=types.Content(parts=[types.Part(text=text, thought=thought)])),
        ])

    async def events():
        yield delta("hidden reasoning", thought=True)
        yield delta("First visible delta")
        await release.wait()
        yield delta(" then the rest.")

    create = AsyncMock(return_value=events())
    runtime = SimpleNamespace(
        settings=SimpleNamespace(groq_model="unused", gemini_model="gemini-3.5-flash"),
        groq_cooldown=SimpleNamespace(active=lambda: True),
        gemini=SimpleNamespace(models=SimpleNamespace(generate_content_stream=create)),
    )
    timing = ChatTiming()
    stream = assistant.answer(runtime, "Question", "en", "[]", timing=timing)
    async with asyncio.timeout(1):
        assert await anext(stream) == "First visible delta"
        assert timing.provider == "gemini"
        assert timing.llm_ttft_ms is not None
        release.set()
        assert "".join([part async for part in stream]) == " then the rest."

    config = create.await_args.kwargs["config"]
    assert config.thinking_config.thinking_level == types.ThinkingLevel.MINIMAL
    assert config.thinking_config.include_thoughts is False
    assert config.http_options.retry_options.attempts == 1
    assert config.http_options.timeout == 35_000


async def test_groq_model_cooldowns_are_independent():
    calls = []

    def respond(request):
        import json
        model = json.loads(request.content)["model"]
        calls.append(model)
        if model == "openai/gpt-oss-120b":
            return httpx.Response(429, headers={"Retry-After": "20"}, json={"error": {"message": "Limited"}})
        return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, text=(
            'data: {"id":"test","object":"chat.completion.chunk","created":1,'
            '"model":"openai/gpt-oss-20b","choices":[{"index":0,"delta":{"content":"The project uses Kafka."}}]}\n\n'
            'data: [DONE]\n\n'
        ))

    http = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    gemini = AsyncMock()
    async with AsyncGroq(api_key="test-key", http_client=http, max_retries=0) as groq:
        runtime = SimpleNamespace(
            settings=SimpleNamespace(groq_model="openai/gpt-oss-120b", groq_fallback_model="openai/gpt-oss-20b", gemini_model="backup"),
            groq=groq, groq_cooldown=assistant.GroqCooldown(), groq_backup_cooldown=assistant.GroqCooldown(),
            gemini=SimpleNamespace(models=SimpleNamespace(generate_content_stream=gemini)),
        )
        for _ in range(2):
            text = "".join([part async for part in assistant.answer(runtime, "What is the stack?", "en", "[]")])
            assert text == "The project uses Kafka."
        assert calls == ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "openai/gpt-oss-20b"]
        assert runtime.groq_cooldown.active()
        assert not runtime.groq_backup_cooldown.active()
        gemini.assert_not_awaited()
