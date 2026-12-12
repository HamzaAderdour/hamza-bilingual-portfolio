# Frontend architecture — Hamza Aderdour

## Source tree and responsibilities

```text
src/
├── components/
│   ├── contact-section.tsx       Contact links and validated preview form
│   ├── experience-section.tsx    Givenchy, Smart City, and AeroVelo cards
│   ├── minime-drawer.tsx       Accessible assistant panel and streamed UI
│   ├── hero-section.tsx          Intro, stack, and copy/link actions
│   ├── portfolio-header.tsx      Sticky navigation and FR/EN switch
│   ├── projects-section.tsx      GitHub/sample repository cards
│   └── ui/                       Existing shadcn primitives
│       ├── accordion.tsx
│       ├── alert-dialog.tsx
│       ├── alert.tsx
│       ├── aspect-ratio.tsx
│       ├── avatar.tsx
│       ├── badge.tsx
│       ├── breadcrumb.tsx
│       ├── button.tsx
│       ├── calendar.tsx
│       ├── card.tsx
│       ├── carousel.tsx
│       ├── chart.tsx
│       ├── checkbox.tsx
│       ├── collapsible.tsx
│       ├── command.tsx
│       ├── context-menu.tsx
│       ├── dialog.tsx
│       ├── drawer.tsx
│       ├── dropdown-menu.tsx
│       ├── form.tsx
│       ├── input-otp.tsx
│       ├── input.tsx
│       ├── label.tsx
│       ├── menubar.tsx
│       ├── navigation-menu.tsx
│       ├── pagination.tsx
│       ├── popover.tsx
│       ├── progress.tsx
│       ├── radio-group.tsx
│       ├── resizable.tsx
│       ├── scroll-area.tsx
│       ├── select.tsx
│       ├── separator.tsx
│       ├── sheet.tsx
│       ├── sidebar.tsx
│       ├── skeleton.tsx
│       ├── slider.tsx
│       ├── sonner.tsx
│       ├── switch.tsx
│       ├── table.tsx
│       ├── tabs.tsx
│       ├── textarea.tsx
│       ├── tooltip.tsx
│       ├── toggle-group.tsx
│       └── toggle.tsx
├── hooks/
│   └── use-mobile.tsx             Existing viewport hook
├── lib/
│   ├── error-capture.ts           Existing error capture
│   ├── error-page.ts              Existing error page helpers
│   ├── lovable-error-reporting.ts Existing preview error reporting
│   ├── portfolio-i18n.ts          FR/EN dictionary and copy types
│   ├── portfolio-profile.ts       Verified personal links and CV setting
│   └── utils.ts                   Existing shared utilities
├── routes/
│   ├── README.md                  Existing route conventions
│   ├── __root.tsx                 Document shell, fonts, and route outlet
│   └── index.tsx                  `/` composition, language, and assistant state
├── services/
│   └── api.ts                     GitHub fetch, mock chat, and contact adapter
├── test/
│   ├── api.test.ts                Service and validation coverage
│   ├── app-routing.test.tsx       Existing route-matching coverage
│   └── setup.ts                   Existing Vitest setup
├── routeTree.gen.ts               Generated route registry; do not edit
├── router.tsx                     Router and request-scoped query client
├── server.ts                      TanStack server entry
├── start.ts                       TanStack Start configuration
└── styles.css                     Global tokens, typography, and portfolio layout
```

## FR/EN translation flow

1. `src/lib/portfolio-i18n.ts` exports the `Language` type (`"fr" | "en"`) and one complete copy dictionary per language. Experience descriptions, navigation, form messages, assistant prompts, and labels live in this dictionary.
2. `src/routes/index.tsx` owns `language`, initially `"fr"`, and reads `portfolioCopy[language]` once per render.
3. `PortfolioHeader` calls `onLanguageChange`; the route updates React state without navigation or reload. The same `copy` object is passed to every section and the MiniMe drawer.
4. An effect synchronizes `document.documentElement.lang` with the selected language. The server-rendered default is French.
5. `fetchFeaturedProjects(username, language)` receives the same language only for its local fallback; live GitHub repository data remains language-neutral.

## Data flow and current limits

- Update bilingual content, social links, skills, and local asset paths in `src/data/portfolio-content.ts`. The profile adapter selects the available localized CV.
- `src/services/api.ts` validates FastAPI responses. The project grid displays synced repositories and links to GitHub when they are unavailable.
- MiniMe consumes NDJSON through the same-origin proxy. The drawer renders sanitized assistant Markdown and sends up to six prior messages from completed exchanges in optional `history`. History stays in the open page. Requests send `pace: false` when reduced motion is enabled to skip artificial direct-reply delays. The terminal sources event marks successful completion.
- Contact submissions go through the service to FastAPI for validation, persistence, and configured email notification.
- The contact schema requires a 2–80 character name, 3–120 character company/email, and 10–1200 character message. Reapply these limits in FastAPI before persistence or delivery.

## Replacing the mock functions with FastAPI

1. Deploy FastAPI over HTTPS and configure its exact public base URL as `VITE_API_BASE_URL` in the app environment. This URL is public configuration, not a secret. Enable CORS for the portfolio origin in FastAPI.
2. At the top of `src/services/api.ts`, add:

   ```ts
   const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
   ```

   Keep the existing exported TypeScript interfaces and `contactNoteSchema` so the frontend contract remains typed and validated.
3. In `submitContactNote(input)`, keep `contactNoteSchema.parse(input)` as the first line. Replace the delay and `{ mode: "mock" }` return with:

   ```ts
   const response = await fetch(`${API_BASE_URL}/contact-notes`, {
     method: "POST",
     headers: { "Content-Type": "application/json" },
     body: JSON.stringify(input),
   });
   if (!response.ok) throw new Error("Contact delivery failed");
   return { mode: "live" as const };
   ```

   Update the function return type to include `"live"`. Make FastAPI validate the same bounds and return an appropriate success/error status; do not log submitted message contents.
4. In `fetchFeaturedProjects(username, language)`, keep the empty/invalid-username guard and replace the GitHub request block with `GET ${API_BASE_URL}/projects/featured?username=${encodeURIComponent(normalizedUsername)}`. Check `response.ok`, parse the JSON as `unknown`, validate it with a Zod schema matching `FeaturedProject[]`, then return `{ projects, source: "github" }`. Keep the existing bilingual sample return in the catch/non-OK paths.
5. In `streamChatMessage(message, language, onChunk)`, keep the current `z.string().trim().min(1).max(500).parse(message)` guard. Replace `assistantAnswer()` and the local chunk loop with `POST ${API_BASE_URL}/assistant/stream` using JSON `{ message: safeMessage, language }` and `Accept: application/x-ndjson`.
6. Define the streaming response as newline-delimited JSON events: `{ "type": "token", "text": "..." }` for each text chunk, then `{ "type": "sources", "sources": [...] }`. Read the response body with `response.body.getReader()`, decode chunks with `TextDecoder`, buffer incomplete lines, parse complete lines as `unknown`, validate each event, call `onChunk(event.text)` only for `token`, and retain validated sources for the final `ChatResponse`.
7. Throw on non-2xx responses, missing response bodies, malformed events, or missing final sources. The drawer already displays an error state. Keep every endpoint call in `src/services/api.ts`; never put private AI or email credentials in browser code.
8. Add or update tests in `src/test/api.test.ts` for endpoint success, invalid payloads, and service failure while retaining the existing contact length and sample-fallback tests.
## Portfolio administration

- Deploy the TanStack Start server with Nitro (Vercel selects the Vercel preset). Set the server-only `PORTFOLIO_BACKEND_URL` to the FastAPI HTTPS origin. Browser requests use the same-origin `/api` proxy and its fixed route allowlist. Keep that prefix on the application server so cookies and the streaming response pass through it. Set the function duration long enough for the GitHub sync and provider requests.
- In FastAPI, set `ADMIN_ORIGIN` to the exact portfolio origin and set a strong `ADMIN_PASSWORD` (at least 12 characters) and independent random `ADMIN_SESSION_SECRET` (at least 32 characters). Keep these values in backend environment settings. The dashboard stays disabled if these settings are incomplete. Use an HTTPS origin in production. For local development use `http://localhost:3000` and start FastAPI on `127.0.0.1:8000`.
- The browser uploads raw files on `/api/admin/assets/*`. Limits are 4,000,000 bytes for each CV and 3,000,000 bytes for the portrait. `/api/assistant/stream` forwards NDJSON chunks directly with cache and transformation disabled. Existing GitHub Actions continue calling FastAPI directly with `X-Admin-Token`.
- The dashboard saves to Neon. `backend/app/portfolio-defaults.json` seeds the database once and provides the bundled fallback. Visitor-facing content refreshes on navigation and window focus. A save conflict requires reloading the latest revision.
