# Hamza Aderdour · Bilingual Portfolio & MiniMe

A French and English engineering portfolio with a publishing dashboard and a streaming assistant grounded in my GitHub projects.

[Visit meethamza.cv](https://meethamza.cv)

[![Portfolio homepage with the MiniMe launcher](docs/portfolio-cover.png)](https://meethamza.cv)

## Architecture

| Layer | Implementation |
|---|---|
| Web | TanStack Start on Vercel, with a same-origin `/api` proxy for NDJSON streaming and admin requests |
| API | Containerized FastAPI on Render |
| Content | Neon PostgreSQL stores bilingual content, assets, featured projects, and recruiter notes |
| Retrieval | Gemini embeddings and Qdrant Cloud index and retrieve README passages. Neon supplies structured project metadata |
| Generation | Groq `openai/gpt-oss-120b` streams replies, with Groq GPT-OSS 20B and Gemini Flash as fallbacks |
| Operations | GitHub Actions triggers project sync. Resend sends contact alerts over HTTPS |

## Engineering highlights

- **Measured RAG latency.** Cold time to first token fell from an earlier baseline of about 10 s to 1.57 s in a live benchmark. Warm Qdrant retrieval took about 69 ms. The backend reuses provider connections, caches portfolio reads and query embeddings, and logs phase and provider timings.
- **Rate-limit failover.** Groq runs with zero SDK retries. Before the first visible token, a `429` pauses the affected model for up to 30 seconds and lets the next eligible model answer. If generation fails for a known portfolio topic, MiniMe can return a sourced summary.
- **Protected publishing.** The fail-closed `/admin` dashboard uses HMAC-signed session cookies backed by revocable server-side sessions. It checks request origins for writes, throttles sign-in attempts, and uses content revisions to prevent stale edits from overwriting newer changes.
- **Automated verification.** Pytest covers backend validation, provider failover, caching, and sync. Vitest covers API contracts and Markdown rendering. Playwright exercises browser flows and streaming.

## Local development

Install Node.js, Bun, Python 3.12, and `uv`. Start the frontend and backend in separate terminals.

```bash
bun install --frozen-lockfile
npm run dev
```

```bash
cd backend
cp .env.example .env
uv sync --frozen
uv run uvicorn app.main:app --reload --port 8000
```

Use [`backend/.env.example`](backend/.env.example) to configure Neon, Qdrant, Groq, Gemini, and optional GitHub, admin, and mail settings. The local frontend proxies requests to port 8000. On Vercel, set the server-only `PORTFOLIO_BACKEND_URL` to the Render HTTPS origin.

```bash
npx tsc --noEmit
npm test
(cd backend && uv run pytest)
```

See the [frontend architecture](FRONTEND_ARCHITECTURE.md) and [content guide](CONTENT_GUIDE.md) for deployment and publishing details.
