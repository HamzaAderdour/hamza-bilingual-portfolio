# AGENTS.md — MiniMe AI Portfolio Monorepo

## Architecture & Stack
- **Frontend (`/src` — root package.json):** TanStack Start + React + TypeScript + Tailwind CSS + shadcn/ui + Zod.
  - Read `FRONTEND_ARCHITECTURE.md` before touching any frontend file.
  - All API calls and Zod schemas live exclusively in `src/services/api.ts` using `VITE_API_BASE_URL`.
- **Backend (`/backend` — Python 3.12 + `uv`):** FastAPI (async), Neon PostgreSQL (`asyncpg` / SQLAlchemy async), Qdrant Cloud (`qdrant-client`), Groq (`openai/gpt-oss-120b`) primary inference + Gemini Flash fallback.
- **GitHub Source of Truth:** 7 public repositories on `HamzaAderdour` tagged `portfolio-featured` (`featured_order` 1–7) containing `portfolio.json` and `README.md`.

## Exact API Contract (Frontend <-> Backend)
1. `GET /projects/featured?username=HamzaAderdour` -> Returns JSON matching `FeaturedProject[]` in `src/services/api.ts` sorted by `featured_order`.
2. `POST /assistant/stream` -> Accepts `{ "message": str, "language": "fr" | "en" }`, returns `application/x-ndjson` stream emitting `{"type": "token", "text": "..."}` lines followed by `{"type": "sources", "sources": [...]}`.
3. `POST /contact-notes` -> Validates `{ "name": 2..80, "contact": 3..120, "message": 10..1200 }`, persists to Neon PostgreSQL, and dispatches an async email alert via `BackgroundTasks`.
4. `POST /admin/sync-github` -> Protected by `X-Admin-Token`; fetches `portfolio-featured` repos + `portfolio.json` + `README.md` from GitHub, upserts structured metadata into Neon PostgreSQL, and refreshes Markdown-chunked vectors in Qdrant Cloud.

## Core Commands
- Frontend dev: `npm run dev`
- Frontend tests & typecheck: `npm test` and `npx tsc --noEmit`
- Backend dev: `cd backend && uv run uvicorn app.main:app --reload --port 8000`
- Backend tests: `cd backend && uv run pytest`

## Engineering & Verification Rules
1. Always start multi-file tasks in `/plan` mode and write/update `PLANS.md` before generating code.
2. Never put API keys, database URLs, or secrets in frontend code or commit `.env` files.
3. Never log submitted contact message bodies or PII in server logs.
4. Before finishing any task, run frontend Vitest/typechecks, backend pytest, and verify live rendering via Playwright MCP with zero console/network errors.
