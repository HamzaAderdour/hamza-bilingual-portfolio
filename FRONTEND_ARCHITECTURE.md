# Frontend architecture

## Application structure

- `src/routes/` defines the public portfolio and the admin dashboard. The root route contains the document shell and error boundary.
- `src/components/` contains the page sections, the MiniMe drawer, and shared UI primitives.
- `src/lib/portfolio-i18n.ts` supplies French and English interface copy. The public page defaults to French and updates the document language when visitors switch. Live profile content and project manifests provide localized content for both languages.
- `src/services/api.ts` owns browser API calls and Zod validation. `src/server.ts` handles server rendering and the fixed same-origin `/api` allowlist.

## Data and streaming

- The public page reads saved CMS content during SSR with a bounded timeout. It renders the uploaded portrait with its asset hash in the URL and an inline preview of that same upload. The optimized WebP is cacheable by the browser and CDN when the URL hash matches. An unavailable CMS yields a neutral frame. Featured repositories still load in the browser, and the profile adapter selects the best available localized CV.
- The MiniMe drawer renders safe Markdown with raw HTML disabled. It sends up to six prior messages from completed exchanges as optional `history` and keeps that history in the open page. Preset questions lock the reply to the UI language. Freeform questions follow the visitor’s message, using the UI language when ambiguous. Reduced-motion requests send `pace: false`.
- The proxy forwards NDJSON without buffering. Version 2 sends the resolved locale at stream start and heartbeats during pauses. Token events carry visible reply text. A terminal sources or error event signals completion.
- Contact submissions use the same-origin proxy. FastAPI validates the required email and optional company and saves the message before dispatching the configured notification. Existing inbox notes retain their original contact value.

## Deployment and administration

- Deploy TanStack Start to Vercel with the Nitro Vercel preset. Set the server-only `PORTFOLIO_BACKEND_URL` to the FastAPI HTTPS origin. Local development proxies to `127.0.0.1:8000`.
- Configure `ADMIN_ORIGIN` with the exact portfolio origin, a strong `ADMIN_PASSWORD` of at least 12 characters, and an independent random `ADMIN_SESSION_SECRET` of at least 32 characters. Incomplete settings disable sign-in. Use HTTPS in production. For local sign-in, use `http://localhost:3000`.
- CV uploads are limited to 4 MB and portraits to 3 MB. The dashboard stores edits in Neon and uses revisions to prevent stale saves. Bundled defaults come from `backend/app/portfolio-defaults.json`.
- GitHub Actions calls FastAPI with `X-Admin-Token`. The portfolio uses the synchronized metadata to render case studies and personal projects.
