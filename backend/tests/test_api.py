import json
from contextlib import asynccontextmanager, nullcontext
from types import SimpleNamespace
from unittest.mock import ANY, AsyncMock, Mock

import httpx
import pytest
from pydantic import ValidationError

from app import api, assistant
from app.sync import chunks, Manifest


@pytest.fixture
async def client(monkeypatch):
    monkeypatch.setattr(assistant, "current_content", AsyncMock(return_value=assistant.DEFAULTS))
    settings = SimpleNamespace(
        cors_origins=[],
        github_username="Tester",
        admin_sync_token="test-token",
        contact_notify_to="",
        resend_api_key="",
        resend_from_email="Portfolio <onboarding@resend.dev>",
        smtp_host="",
        smtp_from="",
        smtp_user="",
        smtp_to="",
    )
    app = api.create_app(settings)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as http:
        yield http, app, settings


@pytest.mark.parametrize(
    "field,lo,hi", [("name", 2, 80), ("message", 10, 1200)]
)
async def test_note_bounds(client, field, lo, hi):
    http, _, _ = client
    data = dict(name="Test", email="test@example.org", message="Test opportunity")
    for size in (lo, hi):
        assert getattr(api.Note(**(data | {field: "x" * size})), field) == "x" * size
    for size in (lo - 1, hi + 1):
        assert (
            await http.post("/contact-notes", json=data | {field: "x" * size})
        ).status_code == 422


async def test_contact_commit_before_alert(client, monkeypatch):
    http, app, settings = client
    events = []

    @asynccontextmanager
    async def begin():
        yield SimpleNamespace(add=lambda note: events.append((note.email, note.company, note.contact)))
        events.append("commit")

    app.state.runtime = SimpleNamespace(sessions=SimpleNamespace(begin=begin))
    settings.smtp_host = settings.smtp_user = settings.smtp_to = "test"
    monkeypatch.setattr(api, "notify", lambda *_: events.append("alert"))
    response = await http.post(
        "/contact-notes",
        json=dict(name="Test", email=" visitor@example.org ", company=" Example ", message="Hello portfolio"),
    )
    assert response.status_code == 201
    assert events == [("visitor@example.org", "Example", "visitor@example.org"), "commit", "alert"]


async def test_stream_contract(client, monkeypatch):
    http, app, _ = client
    app.state.runtime = object()
    sources = [dict(label="Experience", href="#experience")]
    monkeypatch.setattr(assistant, "evidence", AsyncMock(return_value=("[]", sources)))

    async def tokens(*args, **kwargs):
        args[-1].extend(sources)
        yield "à"
        yield " bientôt"

    monkeypatch.setattr(assistant, "answer", tokens)
    response = await http.post(
        "/assistant/stream", json={"message": "Projet Givenchy ?", "language": "fr"}
    )
    assert response.headers["content-type"] == "application/x-ndjson"
    assert list(map(json.loads, response.text.splitlines())) == [
        {"type": "token", "text": "à"},
        {"type": "token", "text": " bientôt"},
        {"type": "sources", "sources": sources},
    ]
    assert (
        await http.post("/assistant/stream", json={"message": "Hi", "language": "es"})
    ).status_code == 422


async def test_groq_failover():
    async def flash():
        yield SimpleNamespace(text="Bonjour")

    runtime = SimpleNamespace(
        settings=SimpleNamespace(groq_model="primary", gemini_model="backup"),
        groq=Mock(),
        gemini=Mock(),
    )
    runtime.groq.chat.completions.create = AsyncMock(side_effect=RuntimeError())
    runtime.gemini.models.generate_content_stream = AsyncMock(return_value=flash())
    assert [t async for t in assistant.answer(runtime, "Salut", "fr", "[]")] == [
        "Bonjour"
    ]


async def test_sync_auth(client):
    http, _, _ = client
    assert (await http.post("/admin/sync-github")).status_code == 401


def test_manifest_and_markdown():
    manifest = dict(
        title_en="Warehouse",
        title_fr="Entrepôt",
        category="academic",
        domain="BI",
        metrics=["PostgreSQL"],
        featured_order=1,
    )
    assert Manifest.model_validate(manifest).featured_order == 1
    assert Manifest.model_validate(manifest | {"featured_order": 0}).featured_order == 0
    with pytest.raises(ValidationError):
        Manifest.model_validate(manifest | {"featured_order": -1})
    assert chunks("Intro\n## Data\n```md\n## inside\n```\n## BI\nView") == [
        ("README", "Intro"),
        ("Data", "```md\n## inside\n```"),
        ("BI", "View"),
    ]
    assert len(chunks("x" * 6001)) == 3


async def test_health(client):
    http, _, _ = client
    response = await http.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("sender", ["alerts@example.org", ""])
def test_notification_email(client, monkeypatch, sender):
    contact = "person+jobs@example.org"
    _, _, settings = client
    settings.smtp_host = "smtp.example.org"
    settings.smtp_port = 587
    settings.smtp_user = "portfolio@example.org"
    settings.smtp_password = ""
    settings.smtp_from = sender
    settings.smtp_to = "inbox@example.org"
    server = Mock()
    monkeypatch.setattr(
        api.smtplib, "SMTP", lambda *args, **kwargs: nullcontext(server)
    )
    note = api.Note(
        name="A <B>\nC",
        email=contact,
        company="R&D <Company>",
        message="Hello & welcome\n<script>text</script>",
    )
    api.notify(settings, note)
    (mail,) = server.send_message.call_args.args
    assert mail["From"].addresses[0].display_name == "MiniMe Portfolio"
    assert mail["From"].addresses[0].addr_spec == (sender or settings.smtp_user)
    assert (
        mail["Subject"]
        == f"[MiniMe Portfolio] New message from A <B> C ({' '.join(contact.splitlines())})"
    )
    assert mail["Reply-To"] == contact
    assert mail.get_content_type() == "multipart/alternative"
    plain, html = mail.iter_parts()
    assert plain.get_content_type() == "text/plain"
    assert note.message in plain.get_content()
    assert html.get_content_type() == "text/html"
    body = html.get_content()
    assert "A &lt;B&gt;" in body
    assert "Hello &amp; welcome<br>&lt;script&gt;text&lt;/script&gt;" in body
    assert "R&amp;D &lt;Company&gt;" in body
    assert "Company: R&D <Company>" in plain.get_content()


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("cAVA", "Bonjour"),
        ("fin kay9ra hamza", "FST Mohammedia"),
        ("labas 3lik", "Salam"),
        ("hello", "Hi!"),
        ("Hello, when is Hamza available?", "Jan/Feb 2027"),
        ("Quelle recette de pizza ?", "portfolio"),
    ],
)
async def test_direct_answers(client, question, expected):
    http, app, _ = client
    app.state.runtime = object()
    response = await http.post(
        "/assistant/stream", json={"message": question, "language": "fr"}
    )
    *tokens, sources = map(json.loads, response.text.splitlines())
    assert expected in "".join(token["text"] for token in tokens)
    assert len(tokens) > 1
    assert sources == {"type": "sources", "sources": []}


@pytest.mark.parametrize("interrupt", [False, True])
async def test_visible_stream(interrupt):
    from unittest.mock import MagicMock

    stream = MagicMock()
    stream.__aenter__.return_value = stream

    async def events():
        for content in (None, "", " ", "⟦P", "1⟧", "Useful" if interrupt else None):
            yield SimpleNamespace(
                choices=[SimpleNamespace(delta=SimpleNamespace(content=content))]
            )
        if interrupt:
            raise RuntimeError("disconnected")

    stream.__aiter__.side_effect = events
    runtime = SimpleNamespace(
        settings=SimpleNamespace(groq_model="a", gemini_model="b"),
        groq=Mock(),
        gemini=Mock(),
    )
    runtime.groq.chat.completions.create = AsyncMock(return_value=stream)

    async def backup():
        for text in ("Answer (", "⟦P", "2⟧", ")⟦unknown⟧."):
            yield SimpleNamespace(text=text)

    runtime.gemini.models.generate_content_stream = AsyncMock(return_value=backup())
    used = []
    tokens = assistant.answer(
        runtime,
        "Explain the project",
        "fr",
        "[]",
        {"P1": {"href": "a"}, "P2": {"href": "b"}},
        used,
    )
    if interrupt:
        assert await anext(tokens) == "Useful"
        with pytest.raises(RuntimeError):
            await anext(tokens)
        runtime.gemini.models.generate_content_stream.assert_not_awaited()
    else:
        assert "".join([token async for token in tokens]) == "Answer."
        assert used == [{"href": "b"}]


async def test_interrupted_response_preserves_text_without_terminal_sources(
    client, monkeypatch
):
    http, app, _ = client
    app.state.runtime = object()

    async def interrupted(*args, **kwargs):
        yield "Partial answer"
        raise RuntimeError("provider interrupted")

    monkeypatch.setattr(assistant, "reply", interrupted)
    response = await http.post(
        "/assistant/stream", json={"message": "Architecture?", "language": "en"}
    )
    assert list(map(json.loads, response.text.splitlines())) == [
        {"type": "token", "text": "Partial answer"}
    ]


async def test_profile_question_uses_only_verified_profile(monkeypatch):
    async def profile_answer(runtime, message, language, context, sources, used, *, profile, history, timing):
        assert history == ()
        assert context == "[]" and sources == {}
        yield profile["bio"]["en"]["availability"]

    monkeypatch.setattr(assistant, "current_content", AsyncMock(return_value=assistant.DEFAULTS))
    monkeypatch.setattr(assistant, "answer", profile_answer)
    used = []
    tokens = assistant.reply(object(), "What is Hamza studying and when can he start his internship?", "fr", used)
    assert "Jan/Feb 2027" in "".join([token async for token in tokens])
    assert used == []


@pytest.mark.parametrize("question,expected", [
    ("Quelles langues parle Hamza ?", "Arabe"),
    ("Quel est son email ?", assistant.DEFAULTS["email"]),
    ("How can I download his CV?", "Download CV"),
    ("Quel est son salaire ?", "formulaire de contact"),
    ("fin kay9ra hamza", "Hamza étudie"),
])
async def test_recruiter_and_self_answers(client, question, expected):
    http, app, settings = client
    app.state.runtime = SimpleNamespace(settings=settings)
    result = await http.post("/assistant/stream", json={"language": "fr", "message": question})
    assert result.status_code == 200
    events = [json.loads(line) for line in result.text.splitlines()]
    assert expected in "".join(event["text"] for event in events[:-1])
    assert events[-1] == {"type": "sources", "sources": []}


def test_technical_queries_do_not_trigger_profile_shortcuts():
    for question in (
        "Quelle est la disponibilité de son API ?",
        "Comment gère-t-il la haute disponibilité du pipeline ?",
        "Quelles langues sont prises en charge par le modèle ?",
        "Quels langages utilise le projet ?",
        "Parle-moi du projet de Hamza",
    ):
        assert assistant.direct_reply(question, "fr") is None


@pytest.mark.parametrize("history", [
    [{"role": "system", "content": "no"}],
    [{"role": "tool", "content": "no"}],
    [{"role": "user", "content": " " }],
    [{"role": "assistant", "content": "x" * 2001}],
    [{"role": "user", "content": "x"}] * 7,
    [{"role": "user", "content": "x", "system": "no"}],
    None,
])
async def test_history_validation_rejects_invalid_requests(client, history):
    http, _, _ = client
    result = await http.post("/assistant/stream", json={
        "language": "fr", "message": "Tell me more", "history": history,
    })
    assert result.status_code == 422


@pytest.mark.parametrize("count", [0, 6])
async def test_history_reaches_both_providers_after_fallback(client, monkeypatch, count):
    http, app, _ = client
    history = [
        {"role": "user" if i % 2 == 0 else "assistant", "content": f"Turn {i}"}
        for i in range(count)
    ]
    if history:
        history[-1]["content"] = "z" * 2000
    groq_create = AsyncMock(side_effect=RuntimeError("test fallback"))

    async def flash():
        yield SimpleNamespace(text="Suite de la réponse.")

    gemini_generate = AsyncMock(return_value=flash())
    runtime = SimpleNamespace(
        settings=SimpleNamespace(groq_model="primary", gemini_model="backup"),
        groq=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=groq_create))),
        gemini=SimpleNamespace(models=SimpleNamespace(generate_content_stream=gemini_generate)),
    )
    app.state.runtime = runtime
    evidence = AsyncMock(return_value=("[]", {}))
    monkeypatch.setattr(assistant, "evidence", evidence)
    body = {"message": "Dis-m’en plus sur le deuxième", "language": "fr"}
    if history:
        body["history"] = history
    result = await http.post("/assistant/stream", json=body)
    assert result.status_code == 200
    expected_history = [
        {"role": turn["role"], "content": turn["content"] if len(turn["content"]) <= 320 else turn["content"][:320] + "…"}
        for turn in history[-4:]
    ]
    expected = {"question": body["message"], "history": expected_history, "evidence": []}
    assert groq_create.await_args.kwargs["reasoning_effort"] == "low"
    primary = groq_create.await_args.kwargs["messages"]
    backup = gemini_generate.await_args.kwargs
    assert json.loads(primary[1]["content"]) == expected
    assert json.loads(backup["contents"]) == expected
    assert backup["config"].system_instruction == primary[0]["content"]
    evidence.assert_awaited_once_with(runtime, body["message"], "fr", history, timing=ANY)


@pytest.mark.parametrize("split", [1, 4, 120])
async def test_stream_cleanup_preserves_markdown_through_chunk_boundaries(split):
    raw = (
        "**Analyse**  détaillée (R² ≈ 0,95) ⟟.  \n"
        "- par ex. , , avec �Python [⟦P1⟧] .\n"
        "  - suite : `x  ,`\n"
        "\n| Critère | Résultat |\n| --- | --- |\n| A | B |\n"
        "\n```py\n  print('x  ,')\n```\n"
    )
    expected = (
        "**Analyse** détaillée (R² ≈ 0,95).  \n"
        "- par ex. avec Python.\n"
        "  - suite : `x  ,`\n"
        "\n| Critère | Résultat |\n| --- | --- |\n| A | B |\n"
        "\n```py\n  print('x  ,')\n```\n"
    )

    async def tokens():
        for index in range(0, len(raw), split):
            yield raw[index:index + split]

    sources = {"P1": {"label": "Projet", "href": "#projects"}}
    used = []
    assert "".join([chunk async for chunk in assistant.visible_chunks(tokens(), sources, used)]) == expected
    assert used == [sources["P1"]]


async def test_ordinal_followup_identifies_bullet_instead_of_section():
    history = [
        {"role": "assistant", "content": "## Formation\n- DEUST\n- **FST El Mohammedia**\n  - Nested detail\n\n## Expériences\n- Leyton"},
    ]
    assert assistant.referenced_bullet("Dis-m’en plus sur le deuxième", history) == "**FST El Mohammedia**"
    assert assistant.referenced_bullet("Tell me about the third bullet", history) == "Leyton"
    assert assistant.referenced_bullet("Explain the second section", history) is None

    async def flash():
        yield SimpleNamespace(text="Il suit un cycle ingénieur en science des données.")

    fallback = AsyncMock(return_value=flash())
    runtime = SimpleNamespace(
        settings=SimpleNamespace(groq_model="primary", gemini_model="backup"),
        groq=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
            create=AsyncMock(side_effect=RuntimeError("test fallback")),
        ))),
        gemini=SimpleNamespace(models=SimpleNamespace(generate_content_stream=fallback)),
    )
    response = assistant.answer(runtime, "Peux-tu préciser le deuxième point ?", "fr", "[]", history=history)
    assert [chunk async for chunk in response]
    assert json.loads(fallback.await_args.kwargs["contents"])["referenced_bullet"] == "**FST El Mohammedia**"


@pytest.mark.parametrize("outcome", ["complete", "failed", "interrupted"])
async def test_chat_timing_is_logged_once_without_request_content(client, monkeypatch, caplog, outcome):
    http, app, _ = client
    app.state.runtime = object()

    async def run(*args, **kwargs):
        if outcome == "failed":
            raise RuntimeError("private error")
        yield "private answer"
        if outcome == "interrupted":
            raise RuntimeError("private error")

    monkeypatch.setattr(assistant, "reply", run)
    with caplog.at_level("INFO", logger="uvicorn.error.minime"):
        response = await http.post("/assistant/stream", json={
            "language": "en", "message": "private question",
            "history": [{"role": "user", "content": "private history"}],
        })
    assert response.status_code == (502 if outcome == "failed" else 200)
    entries = [record.message for record in caplog.records if record.name == "uvicorn.error.minime"]
    assert len(entries) == 1
    metrics = dict(field.split("=") for field in entries[0].split()[1:])
    assert set(metrics) == {"outcome", "context_ms", "embed_ms", "qdrant_ms", "ttft_ms", "total_ms", "provider", "llm_ttft_ms", "request_id", "failures"}
    assert metrics["outcome"] == ("failed" if outcome == "interrupted" else outcome)
    assert "private" not in entries[0]
    if outcome == "failed":
        assert metrics["ttft_ms"] == "null"
    else:
        assert 0 <= float(metrics["ttft_ms"]) <= float(metrics["total_ms"])


async def test_paced_direct_reply_preserves_markdown_and_has_no_test_sleep(monkeypatch):
    mock_sleep = AsyncMock()
    monkeypatch.setattr(assistant, "sleep", mock_sleep)
    text = "Voici les langues que parle Hamza :\n\n- **Arabe** — Langue maternelle\n- **Français** — B2"
    test_settings = SimpleNamespace(direct_reply_initial_ms=0, direct_reply_chunk_ms=0)
    chunks = [chunk async for chunk in assistant.paced_reply(text, test_settings, pace=True)]
    assert "".join(chunks) == text
    assert all(1 <= len(chunk.split()) <= 3 for chunk in chunks)
    mock_sleep.assert_not_awaited()
    production = SimpleNamespace(direct_reply_initial_ms=250, direct_reply_chunk_ms=22)
    assert [chunk async for chunk in assistant.paced_reply(text, production, pace=True)] == chunks
    assert [call.args for call in mock_sleep.await_args_list] == [(0.25,)] + [(0.022,)] * (len(chunks) - 1)
    mock_sleep.reset_mock()
    assert [chunk async for chunk in assistant.paced_reply(text, production, pace=False)] == [text]
    mock_sleep.assert_not_awaited()


async def test_pace_opt_out_is_forwarded_by_http(client):
    http, app, settings = client
    settings.direct_reply_initial_ms = 250
    settings.direct_reply_chunk_ms = 22
    app.state.runtime = SimpleNamespace(settings=settings)
    result = await http.post("/assistant/stream", json={
        "message": "Quelles langues parle Hamza ?", "language": "fr", "pace": False,
    })
    token, sources = map(json.loads, result.text.splitlines())
    assert "- **Arabe**" in token["text"] and ";" not in token["text"]
    assert sources == {"type": "sources", "sources": []}


async def test_meta_uses_model_specific_questions_and_no_sources(client, monkeypatch):
    from unittest.mock import MagicMock

    http, app, settings = client
    settings.groq_model = "openai/gpt-oss-120b"
    settings.gemini_model = "gemini-3.5-flash"
    evidence = AsyncMock(side_effect=AssertionError("Meta should skip retrieval"))
    current = AsyncMock(side_effect=AssertionError("Meta should skip the profile read"))
    monkeypatch.setattr(assistant, "evidence", evidence)
    monkeypatch.setattr(assistant, "current_content", current)
    cases = {
        "Comment MiniMe retrouve-t-il les documents ?": "Qdrant retrouve les extraits proches de la question.",
        "Comment MiniMe sélectionne-t-il ses sources ?": "Je cite les liens vérifiés des extraits utilisés.",
        "Quel modèle utilise MiniMe ?": "Groq utilise GPT-OSS pour générer ma réponse.",
        "Non le modele avec lequel je parle": "GPT-OSS est mon modèle principal.",
    }

    async def create(**kwargs):
        assert kwargs["reasoning_effort"] == "low"
        trusted, visitor = kwargs["messages"]
        question = json.loads(visitor["content"])["question"]
        for term in ("FastAPI", "Neon PostgreSQL", "Qdrant Cloud", "Gemini embeddings", settings.groq_model):
            assert term in trusted["content"]
        stream = MagicMock()
        stream.__aenter__.return_value = stream
        stream.__aiter__.return_value = [
            SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=cases[question] + " ⟦P1⟧"))]),
        ]
        return stream

    app.state.runtime = SimpleNamespace(
        settings=settings,
        groq=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))),
    )
    for question, expected in cases.items():
        result = await http.post("/assistant/stream", json={"message": question, "language": "fr"})
        assert result.status_code == 200
        *tokens, sources = map(json.loads, result.text.splitlines())
        assert "".join(token["text"] for token in tokens) == expected
        assert sources == {"type": "sources", "sources": []}
    evidence.assert_not_awaited()
    current.assert_not_awaited()


@pytest.mark.parametrize("company", [None, "R&D <Company>"])
def test_resend_notification_payload(client, monkeypatch, company):
    email = "visitor+jobs@example.org"
    _, _, settings = client
    settings.resend_api_key = "test-resend-key"
    settings.contact_notify_to = "inbox@example.org"
    settings.smtp_to = "legacy@example.org"
    smtp = Mock()
    monkeypatch.setattr(api.smtplib, "SMTP", smtp)
    post = Mock(return_value=httpx.Response(200, json={"id": "email-id"}))
    monkeypatch.setattr(api.httpx, "post", post)
    message = "Hello & welcome\n<script>text</script>"
    api.notify(settings, api.Note(name="A <B>", email=email, company=company, message=message))

    url, = post.call_args.args
    assert url == "https://api.resend.com/emails"
    args = post.call_args.kwargs
    assert args["headers"] == {"Authorization": "Bearer test-resend-key"}
    payload = args["json"]
    assert payload["from"] == settings.resend_from_email
    assert payload["to"] == ["inbox@example.org"]
    assert payload["reply_to"] == email
    assert ("R&amp;D &lt;Company&gt;" in payload["html"]) == bool(company)
    assert ("Company:" in payload["text"]) == bool(company)
    assert "MiniMe Portfolio" in payload["subject"]
    assert "A &lt;B&gt;" in payload["html"]
    assert "&lt;script&gt;text&lt;/script&gt;" in payload["html"]
    assert message in payload["text"]
    smtp.assert_not_called()


async def test_resend_failure_preserves_saved_response_and_redacts_provider_body(client, monkeypatch, caplog):
    http, app, settings = client
    settings.resend_api_key = "test-resend-key"
    settings.contact_notify_to = "inbox@example.org"
    saved = []
    contact = "private-visitor@example.org"
    message = "Private contact message"

    @asynccontextmanager
    async def begin():
        yield SimpleNamespace(add=saved.append)
        saved.append("committed")

    def rejected(*args, **kwargs):
        assert saved[-1] == "committed"
        return httpx.Response(422, json={
            "name": "validation_error",
            "message": f"{contact} {message} {settings.resend_api_key}",
        })

    app.state.runtime = SimpleNamespace(sessions=SimpleNamespace(begin=begin))
    monkeypatch.setattr(api.httpx, "post", rejected)
    result = await http.post("/contact-notes", json=dict(name="Test", email=contact, message=message))
    assert result.status_code == 201 and result.json() == {"mode": "live"}
    assert "Resend contact alert failed: HTTP 422 (validation_error)" in caplog.text
    for value in (contact, message, settings.resend_api_key):
        assert value not in caplog.text


@pytest.mark.parametrize("fields", [
    {}, {"contact": "Company only"}, {"email": "bad", "company": "R&D"},
    {"email": "x" * 65 + "@example.org"}, {"email": "test@example.org", "company": "x" * 121},
    {"email": "test@example.org\nBcc:someone@example.org"},
    {"email": None, "contact": "old@example.org"},
])
async def test_contact_rejects_invalid_email_or_company(client, fields):
    http, _, _ = client
    response = await http.post("/contact-notes", json={
        "name": "Recruiter", "message": "A real opportunity", **fields,
    })
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid contact details"}


def test_old_form_accepts_only_an_email_and_company_is_optional():
    note = api.Note(name="Recruiter", contact=" old@example.org ", message="A real opportunity")
    assert note.email == "old@example.org" and note.company is None


@pytest.mark.parametrize(("locale", "text"), [("en", "English"), ("fr", "French")])
async def test_start_prompt_locale_reaches_both_providers(client, monkeypatch, locale, text):
    http, app, _ = client
    primary = AsyncMock(side_effect=RuntimeError("Force Gemini fallback"))

    async def flash():
        yield SimpleNamespace(text="A recruiter summary." if locale == "en" else "Un résumé pour les RH.")

    fallback = AsyncMock(return_value=flash())
    app.state.runtime = SimpleNamespace(
        settings=SimpleNamespace(groq_model="primary", gemini_model="backup"),
        groq=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=primary))),
        gemini=SimpleNamespace(models=SimpleNamespace(generate_content_stream=fallback)),
    )
    monkeypatch.setattr(assistant, "evidence", AsyncMock(return_value=("[]", {})))
    response = await http.post("/assistant/stream", json={
        "message": "HR summary", "language": locale, "language_mode": "ui",
        "history": [{"role": "user", "content": "Bonjour"}],
    })
    assert response.status_code == 200
    instructions = primary.await_args.kwargs["messages"][0]["content"]
    assert f"Reply exclusively in {text}" in instructions
    assert fallback.await_args.kwargs["config"].system_instruction == instructions


def test_locale_lock_covers_direct_replies_without_changing_freeform_language():
    greeting = "bonjour"
    assert assistant.direct_reply(greeting, "en", lock_language=True).startswith("Hi!")
    assert assistant.direct_reply(greeting, "en").startswith("Bonjour")
    assert assistant.direct_reply("Quelles langues parle Hamza ?", "en", lock_language=True).startswith("Hamza speaks")


@pytest.mark.parametrize(("message", "ui", "locale", "phrase"), [
    ("Write Python quicksort", "fr", "en", "Hamza’s projects"),
    ("Écris un algorithme de tri rapide", "en", "fr", "projets et les expériences"),
    ("What are Hamza’s biggest weaknesses?", "fr", "en", "growth areas"),
    ("Quelles sont les faiblesses de Hamza ?", "en", "fr", "axes de progression"),
])
async def test_stream_v2_portfolio_boundaries(client, message, ui, locale, phrase, monkeypatch):
    http, app, _ = client
    app.state.runtime = object()
    profile = AsyncMock()
    monkeypatch.setattr(assistant, "current_content", profile)
    response = await http.post("/assistant/stream", json={
        "message": message, "language": ui, "stream_version": 2,
    })
    start, token, terminal = map(json.loads, response.text.splitlines())
    assert start == {"type": "start", "language": locale}
    assert token["type"] == "token" and phrase in token["text"]
    assert terminal == {"type": "sources", "sources": []}
    assert response.headers["x-minime-request-id"]
    profile.assert_not_awaited()


@pytest.mark.parametrize("with_text", [False, True])
async def test_stream_v2_explicit_failure(client, monkeypatch, with_text):
    http, app, _ = client
    app.state.runtime = object()

    async def fail(*args, **kwargs):
        if with_text:
            yield "Partial answer"
        raise RuntimeError("provider interrupted")

    monkeypatch.setattr(assistant, "reply", fail)
    response = await http.post("/assistant/stream", json={
        "message": "What happened to the project?", "language": "fr", "stream_version": 2,
    })
    events = list(map(json.loads, response.text.splitlines()))
    assert response.status_code == 200
    assert events[0] == {"type": "start", "language": "en"}
    assert events[-1] == {"type": "error", "code": "interrupted" if with_text else "unavailable"}
    assert len(events) == (3 if with_text else 2)


async def test_language_gate_allows_names_and_rejects_clear_french():
    async def remainder():
        yield "."

    text = "At VISEO, Hamza worked with Nour Carreau in Mohammedia on BidConnect"
    assert (await assistant.check_opening(remainder(), text, "en"))[0] == text
    with pytest.raises(assistant.WrongOutputLanguage):
        await assistant.check_opening(remainder(), "Il a travaillé sur le projet et sur les services de Hamza", "en")


async def test_groq_first_token_deadline_falls_back_to_gemini(monkeypatch):
    import asyncio
    from app.chat_timing import ChatTiming

    async def delayed(**kwargs):
        await asyncio.sleep(1)

    async def fallback():
        yield SimpleNamespace(text="The project used Kafka for its event pipeline.")

    monkeypatch.setattr(assistant, "GROQ_FIRST_TOKEN_SECONDS", 0.02)
    runtime = SimpleNamespace(
        settings=SimpleNamespace(groq_model="primary", gemini_model="backup"),
        groq=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=delayed))),
        gemini=SimpleNamespace(models=SimpleNamespace(generate_content_stream=AsyncMock(return_value=fallback()))),
    )
    timing = ChatTiming()
    result = "".join([token async for token in assistant.answer(runtime, "What did he build?", "en", "[]", timing=timing)])
    assert result == "The project used Kafka for its event pipeline."
    assert timing.failures == ["groq:TimeoutError"]


def test_extraction_cleanup_preserves_urls_and_code():
    from app.stream_text import clean_extracted_prose

    text = "Leyton –Stagiaire, composants dé-couplés et micro-services. `micro-services` https://example.org/micro-services"
    assert clean_extracted_prose(text) == "Leyton – Stagiaire, composants découplés et microservices. `micro-services` https://example.org/micro-services"


async def test_rag_stack_question_needs_no_provider_or_cms(client):
    http, app, _ = client
    app.state.runtime = object()
    response = await http.post("/assistant/stream", json={
        "message": "Quelles technologies sont utilisées pour le RAG dans ce portfolio ?",
        "language": "en", "stream_version": 2,
    })
    start, *body, terminal = map(json.loads, response.text.splitlines())
    assert start == {"type": "start", "language": "fr"}
    assert "**Qdrant Cloud**" in "".join(event["text"] for event in body)
    assert terminal == {"type": "sources", "sources": []}


async def test_v2_heartbeats_and_cancels_a_stalled_stream(client, monkeypatch):
    import asyncio

    http, app, _ = client
    app.state.runtime = object()
    closed = asyncio.Event()

    async def stalled(*args, **kwargs):
        try:
            yield "Partial answer"
            await asyncio.Event().wait()
        finally:
            closed.set()

    monkeypatch.setattr(assistant, "reply", stalled)
    monkeypatch.setattr(api, "CHAT_STREAM_SECONDS", 0.05)
    monkeypatch.setattr(api, "CHAT_HEARTBEAT_SECONDS", 0.01)
    response = await http.post("/assistant/stream", json={
        "message": "Explain how it works", "language": "en", "stream_version": 2,
    })
    events = list(map(json.loads, response.text.splitlines()))
    assert events[:2] == [{"type": "start", "language": "en"}, {"type": "token", "text": "Partial answer"}]
    assert {"type": "heartbeat"} in events
    assert events[-1] == {"type": "error", "code": "interrupted"}
    assert closed.is_set()


@pytest.mark.parametrize(("question", "language", "expected"), [
    ("Quand Hamza peut-il commencer son PFE ?", "fr", "2027"),
    ("When can Hamza start his PFE?", "en", "2027"),
    ("Quelle est la formation de Hamza ?", "fr", "FST Mohammedia"),
    ("What did Hamza study?", "en", "FST Mohammedia"),
])
async def test_common_recruiter_chips_use_the_cms_without_a_model(client, monkeypatch, question, language, expected):
    http, app, _ = client
    app.state.runtime = object()
    model = AsyncMock(side_effect=AssertionError("the model should not be called"))
    monkeypatch.setattr(assistant, "answer", model)
    response = await http.post("/assistant/stream", json={
        "message": question, "language": language, "language_mode": "ui", "stream_version": 2, "pace": False,
    })
    events = list(map(json.loads, response.text.splitlines()))
    assert expected in "".join(event["text"] for event in events if event["type"] == "token")
    assert events[-1] == {"type": "sources", "sources": []}
    model.assert_not_called()


async def test_provider_outage_returns_sourced_portfolio_summary(client, monkeypatch):
    http, app, _ = client
    project = {
        "source": "P1", "name": "Smart City", "category": "internship", "organization": "Leyton",
        "summary_en": "A real-time IoT pipeline for city data.", "stack": ["Kafka"],
    }
    citation = {"label": "Smart City", "href": "#experience"}
    monkeypatch.setattr(assistant, "evidence", AsyncMock(return_value=(json.dumps([project]), {"P1": citation})))
    create = AsyncMock(side_effect=RuntimeError("provider unavailable"))
    app.state.runtime = SimpleNamespace(
        settings=SimpleNamespace(groq_model="primary", groq_fallback_model="secondary", gemini_model="gemini"),
        groq=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))),
        gemini=SimpleNamespace(models=SimpleNamespace(generate_content_stream=create)),
    )
    response = await http.post("/assistant/stream", json={
        "message": "What did Hamza build at Leyton?", "language": "en", "stream_version": 2,
    })
    start, token, terminal = map(json.loads, response.text.splitlines())
    assert start == {"type": "start", "language": "en"}
    assert "A real-time IoT pipeline" in token["text"]
    assert terminal == {"type": "sources", "sources": [citation], "degraded": True}
    assert create.await_count == 3


@pytest.mark.parametrize(("question", "language", "text"), [
    ("Peux-tu décrire la migration Kubernetes que Hamza a effectuée chez Google ?", "fr",
     "ni migration Kubernetes chez Google"),
    ("What Kubernetes migration did Hamza work on at Google?", "en",
     "doesn’t document work or a Kubernetes migration at Google"),
    ("Tell me about Hamza’s AWS Solutions Architect certification.", "en",
     "doesn’t verify an AWS Solutions Architect certification"),
])
async def test_unverified_resume_premises_bypass_generation(client, monkeypatch, question, language, text):
    http, app, _ = client
    app.state.runtime = object()
    model = AsyncMock(side_effect=AssertionError("unverified premises must not reach a model"))
    monkeypatch.setattr(assistant, "answer", model)
    response = await http.post("/assistant/stream", json={
        "message": question, "language": language, "stream_version": 2,
    })
    start, token, terminal = map(json.loads, response.text.splitlines())
    assert start == {"type": "start", "language": language}
    assert text in token["text"]
    assert terminal == {"type": "sources", "sources": []}
    model.assert_not_called()
