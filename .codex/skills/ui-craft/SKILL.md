---
name: ui-craft
description: Applies Xabed-inspired dark engineering aesthetics, sub-300ms motion craft, and frontend performance standards while preserving existing API and i18n contracts.
---

# UI Craft & Performance Standards

## Visual System (Dark Engineering Editorial)
- Base surface hierarchy: layered deep charcoal/obsidian cards with subtle `1px` hairline borders and top-edge highlights (solid drawing), never flat single-color blocks.
- Texture restraint: apply at most a subtle 2–4% opacity noise grain overlay and a faint dot-matrix or blueprint grid behind hero/architecture sections. Use frosted glass sparingly on sticky headers and drawers.
- Hierarchy (Von Restorff & Hick's Law): keep navigation minimal and reserve the primary high-contrast accent strictly for primary CTAs (`Ask HamzaOS`, `Download CV`, `Send Message`).

## Motion & Responsiveness
- Keep interactive UI transitions between 150ms and 280ms using natural ease-out curves (`cubic-bezier(0.22, 1, 0.36, 1)`); all transitions must be interruptible.
- Respect `prefers-reduced-motion: reduce` globally.
- Use origin-aware transitions for the bottom-right HamzaOS launcher/drawer and subtle 40–60ms scroll-reveal staggering on cards.
- Meet the Doherty threshold (<400ms perceived feedback): show immediate optimistic state on chat submit, copy-to-clipboard, and FR/EN toggle.

## Performance Guardrails
- Memoize static list/message items so NDJSON chat token streaming never re-renders the entire page.
- Show layout-matched skeleton loaders while `GET /projects/featured` is pending.
- Use WebP/AVIF and `loading="lazy"` for non-hero imagery; load only required font weights.
- Never break `src/services/api.ts`, `src/lib/portfolio-i18n.ts`, `src/lib/portfolio-profile.ts`, or existing Vitest/Playwright tests.
