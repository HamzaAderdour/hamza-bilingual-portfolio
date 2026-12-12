# FastAPI backend and live portfolio integration

1. Initialize Python 3.12 with uv, lock the dependencies, and build a Docker image. Protect backend/app/.env, load backend/.env preferentially, and document configuration names in a blank example.
2. Create Neon tables during FastAPI lifespan. Authenticate and serialize GitHub sync, validate all featured manifests, chunk each pinned README by heading, embed with Gemini, stage deterministic Qdrant points, then publish the active revisions in SQL. Return ordered frontend project records.
3. Retrieve structured metadata and the top five active README chunks. Stream localized Groq answer tokens and terminal sources, with Gemini Flash fallback before the first visible token.
4. Validate contact input, persist before responding, and send optional SMTP alerts through background tasks without logging personal information.
5. Wire the three frontend services, preserving localized offline behavior and explicit errors. Distinguish saved notes from local previews.
6. Verify Vitest, typecheck, backend pytest, one live authenticated sync, database/vector counts, and both languages in Playwright on ports 3000/8000.

## Verification results

- TypeScript passed. Vitest passed all 11 tests. Backend pytest passed all 9 tests, including a staged sync failure, rollback, retry, and stale-vector cleanup.
- The authenticated live sync returned HTTP 200 and published seven repositories. Neon order and exact Qdrant counts were verified independently.

| Order | Repository | Active README chunks |
| --- | --- | ---: |
| 1 | sql-data-warehouse-project | 36 |
| 2 | smartCity_etlPipeline | 5 |
| 3 | givenchy-anaplan-epm-case-study | 5 |
| 4 | BidConnect | 5 |
| 5 | camunda-bpmn-quote-automation | 4 |
| 6 | moroccan-real-estate-avm | 4 |
| 7 | hotel-cancellation-glm-r | 4 |
| | **Total** | **63** |

- Playwright MCP used an isolated Edge session on localhost. Both languages rendered the ordered cards and completed sourced NDJSON answers. The run recorded zero browser errors, failed requests, or HTTP errors.
- Both Groq generation and Gemini Flash generation after a simulated Groq outage passed live checks. The SDK's stable API accepted gemini-3.5-flash for streaming.
- The contact endpoint returned HTTP 201, the synthetic row matched the submitted fields in Neon, and the verification removed it. SMTP was unconfigured. The background alert path was exercised with a test double.
- The local Docker image built successfully. The credential file is loaded from its existing backend/app/.env location for development and excluded from Git and the image.

## Production hardening

Accept JSON and comma-separated CORS settings and document the four loopback defaults.
Format recruiter alerts as branded multipart email with conditional Reply-To.
Add a lightweight health endpoint and a daily/manual GitHub Actions sync.
Verify settings, email headers and escaping, health, frontend and backend suites, live rendering, and staged paths.

## HamzaOS grounding and drawer
Add the verified recruiter profile, localized greetings and refusals, evidence-only citations, and visible-token failover. Preserve partial replies. Add a fixed launcher, empty-state starters, and contextual follow-ups. Verify provider edge cases, frontend suites, and live FR/EN drawer interactions.

## Editorial portfolio redesign

### Xabed reference
Playwright MCP inspected https://xabed.framer.website/ at 1440×900 and 390×844. Observed canvas #131313, deep surface #070707, raised surface #1f1f1f, accent #c9f31d, white text, and muted #9f9f9f. Framer cards use 1px white at 20% and 20px corners, and outlined pills use 999px corners. Mobile navigation uses 1px white at 40% and 12px corners. Desktop/mobile Urbanist hero sizes are 80/76px and 48/45.6px at 400. Section sizes are 50/55px and 32/35.2px at 700. Card titles are 24/34px and 20/28.3px at 700. Body uses Inter 16/26.7px, and navigation uses Rubik 16/20.8px and 15/19.5px at 500.
The desktop container provides 1290px usable width inside 1330px with 20px inner gutters. Mobile has 350px usable width. Hero vertical padding is 126/120px desktop and 100/60px mobile. Title gaps are 20/14px and project stack gaps are 60/30px. Desktop skills use three columns with 24px gaps. Experience has a supporting column and a two-column grid with 30px gaps. Mobile stacks both with 24px gaps. Desktop header is fixed, while mobile navigation occupies 83px in flow.

### Implementation
Build a distinct engineering portfolio with Inter, a #101318 canvas, #171d25 cards, #202934 raised surfaces, and #a9edcc primary actions. Add hero texture, local copy and portfolio actions, three industrial cards, verified education, grouped skills, and a high-contrast contact form. Use a 12-column desktop project grid with matching skeleton and live spans of 6, 6, 4, 4, 4, 6, 6. Use two tablet columns and one mobile column. Keep the live API order and verified GitHub manifest badges in a frontend display map. Preserve FR/EN switching and all API contracts. Memoize static sections and chat bubbles. Use interruptible motion and reduced-motion alternatives. Verify TypeScript, Vitest, pytest, and four bilingual desktop/mobile browser captures.

### Redesign verification
TypeScript, 11 Vitest tests, and 25 pytest tests passed. Playwright verified the desktop 2–3–2 arrangement, matching skeleton spans, and one-column mobile layout in both languages. Live checks covered clipboard actions, recruiter form validation, the launcher, contextual chat, follow-ups, focus restoration, and reduced motion. React recorded 46 follow-up commits with renders limited to the new user and assistant bubbles. The configured Lovable CV URL returned HTTP 404 locally. The checkout contains the asset descriptor and requires the original PDF or a reachable asset host for a successful download.

## MiniMe content, theme, and visual polish
Playwright MCP measured Xabed's main portrait at 518×592 desktop and 343×392 mobile, a 7:8 crop. Skills gaps are 24px and experience gaps narrow from 30px to 24px. Use an original 7:8 portrait frame, 16:9 card previews, 580ms one-time reveals with 50ms stagger, and reduced-motion alternatives. Centralize bilingual personal content and asset paths, add pre-paint dark/light selection and localized local CV discovery, rebrand assistant and email to MiniMe, and sync optional commit-pinned covers transactionally. Verify tests and eight desktop/mobile × FR/EN × light/dark combinations.

### Polish verification
TypeScript, 11 Vitest tests and 29 pytest tests passed. Playwright MCP verified seven live projects and three experiences in all eight desktop/mobile, French/English and dark/light combinations. The desktop grid retained the 2–3–2 rhythm and the mobile grid stacked without horizontal overflow. The browser recorded zero console errors, failed HTTP responses or unexpected request failures during the layout and contextual chat checks. An English-only temporary PDF downloaded successfully from both language settings. The empty CV directory correctly disables the control.

## GitHub experience and light portfolio
Read the localized CVs and compare internship and education facts. Add backward-compatible GitHub metadata to the featured API and use it to build chronological internship rows and separate personal cards. Stage cover filenames and provide a publish-and-sync helper. Use a single light theme, HA favicon, standalone skills grid and education timeline. Update MiniMe's third-person voice and stream handling, then verify the backend, frontend, and bilingual desktop/mobile layouts.

### GitHub layout verification
Published all seven manifests and synced seven repositories and 63 README chunks. The two CVs confirm internship dates and locations. Their combined bachelor’s date range is 2021–2024, while the page uses the requested split between the bachelor’s and DEUST. Playwright MCP checked FR and EN at 1440×900 and 390×844 and verified both reported MiniMe questions over the local FastAPI connection.

## Secure portfolio admin
Add seeded Neon content and asset storage, live public reads and MiniMe context, revocable password sessions, and a same-origin /api proxy. Cap PDFs at 4,000,000 bytes and portraits at 3,000,000 bytes. Stream MiniMe NDJSON through the proxy without buffering. Build profile and uploads, skills and education, GitHub sync, and recruiter inbox tabs. Verify persisted edits, upload limits, and live incremental streaming through /api in Playwright.

### Admin verification
TypeScript, 13 Vitest tests, 36 pytest tests, and the Vercel preset build passed. Playwright verified login, both language edits on the public page, CV upload/download, and logout at 1440×900 and 390×844 using an isolated database. It observed an assistant token before the controlled /api response closed, then completed a separate live provider reply through the same proxy with its terminal NDJSON event. No unexpected browser console or network errors were recorded.

## Scroll-to-top, skill icons, and spoken languages
Move the top anchor off the sticky header and share reduced-motion-aware document scrolling. Bundle the requested 82 technologies in eight searchable categories, sharing icon validation and rendering. Add an ordered bilingual spoken-language editor, backfill missing language data once without replacing saved content, and use live languages in MiniMe's direct answers and trusted prompt. Verify all three flows in Playwright against an isolated database.

### Navigation and language verification
TypeScript, 15 Vitest tests, and 38 pytest tests passed. Playwright reached scrollY 0 from the bottom via both HA links and the footer text link at 1440×900 and 390×844, including reduced motion. It counted 82 local icon options, published and rendered Apache Spark, and confirmed saved language edits and ordering in the live MiniMe stream. Checks used an isolated database and recorded no browser console or network errors.

## MiniMe formatting, memory, and reliability
Render assistant Markdown safely in the drawer, including contained GFM tables. Send at most six recent messages from completed exchanges, with bounded content, through the existing NDJSON endpoint. Ground follow-ups in verified evidence, tighten shortcuts, and sanitize streamed prose without changing Markdown syntax. Verify both providers' request history, recruiter and technical questions, and live desktop and mobile drawer behavior.

### MiniMe reliability verification
TypeScript, 18 Vitest tests, and 60 pytest tests passed. Playwright verified the live French HR summary rendered bold text and lists, and the next turn sent the previous exchange and elaborated on its second bullet. A controlled mobile stream showed text before completion, contained a wide GFM table, and kept visitor HTML as text. No console or network errors were observed. Verification used an isolated backend.

## MiniMe response latency
Cache chat profile and project snapshots for five minutes in the single-worker backend and invalidate each after its transaction commits. Cache up to 128 query embeddings, overlap cold project and embedding requests, and reuse the GitHub HTTP client. Preserve Groq low reasoning, Gemini fallback, and five-result version-filtered retrieval. Log non-PII phase timings and cover write invalidation, cache races, and provider behavior in pytest.

### Latency verification
68 pytest tests passed, including cache coalescing and expiry, commit invalidation even when Qdrant cleanup fails, concurrent project/embedding reads, and non-PII timing logs. TypeScript and 18 Vitest tests passed. An isolated Playwright smoke test rendered two NDJSON replies with zero browser errors and emitted one INFO timing record per reply.

## MiniMe naturalness, pacing, and live latency
Pace direct replies with a 250 ms opening pause and 22 ms word chunks, with a reduced-motion opt-out. Route architecture questions to the existing providers with trusted stack context and empty sources. Polish French copy and benchmark three fresh-process and immediate-repeat pairs against the configured services.

### Pacing verification and live benchmark
67 pytest tests, TypeScript, and 18 Vitest tests passed. Playwright confirmed eight direct-reply chunks with the typing indicator at desktop width and one chunk with reduced motion at mobile width, with zero browser errors. Fresh local processes connected to the configured live services showed cold/warm TTFT of 679/251 ms for languages, 537/153 ms for source selection, and 1,569/29,874 ms for Smart City RAG on the final run. Warm RAG embedding was a cache hit and Qdrant took 69 ms. A separate upstream status trace was used to investigate the generation delay.
The traced warm RAG repeat returned Groq HTTP 429 twice, with Retry-After values of 3 s and 1 s, before HTTP 200. That repeat reached first token in 5,014 ms. Provider throttling remains the observed bottleneck after the cache hits.

## Groq rate-limit failover
Disable Groq SDK retries and set an eight-second timeout. Immediately fall back to Gemini Flash on a pre-token rate limit, with a bounded process-local cooldown. Verify the actual SDK against a mocked 429 and repeat the live Smart City latency check.

The live Smart City pair reached first token in 1,955 ms cold and 462 ms warm. Both Groq requests returned HTTP 200. The mocked-SDK regression covered HTTP 429, immediate Gemini failover, cooldown bypass, and expiry. 69 pytest tests, 18 Vitest tests, TypeScript, and the Playwright NDJSON smoke check passed.

## Gemini fallback TTFT
Set Gemini 3.5 Flash thinking to minimal, keep async deltas and the lifespan client, and bound generation HTTP attempts and timeout. Record provider and provider TTFT separately from end-to-end TTFT. Repeat the two-request live fallback benchmark with an injected Groq 429.

The same live, injected-429 request pair reached first token in 2,035 ms and 867 ms. Gemini provider TTFT was 915 ms and 798 ms. One Groq attempt was observed across both requests. The fallback test confirms thought deltas are excluded and visible text is available before the stream finishes. 70 pytest tests, TypeScript, and 18 Vitest tests passed.

## Contact notifications on Render
Prefer Resend HTTPS when a key is configured, retaining local SMTP fallback and the existing save-first HTTP response. Share the branded alert content, validate Reply-To, and log status plus a safe Resend error code. Verify both delivery paths without sending live email.
