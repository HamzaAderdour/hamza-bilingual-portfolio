---
name: verify-stack
description: Runs TypeScript/Vitest checks, FastAPI pytest suite, and verifies the live TanStack + FastAPI integration in Playwright with zero console or network errors.
---

# Full-Stack Verification Workflow
1. Run `npx tsc --noEmit` and `npm test` in the repo root to confirm all frontend contracts and `src/test/api.test.ts` pass.
2. Run `cd backend && uv run pytest` to verify FastAPI endpoints, NDJSON streaming format, and Pydantic validation bounds.
3. Start FastAPI (`port 8000`) and the frontend (`port 3000`) in the background if not already running.
4. Use Playwright MCP to open the local app, toggle `FR | EN`, verify featured GitHub cards load from FastAPI, send a test message in HamzaOS Drawer, and verify zero 4xx/5xx or browser console errors.
