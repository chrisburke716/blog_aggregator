---
id: T-042
title: "Footnote links in article bodies don't jump: ingestion strips ids"
milestone: —
status: todo
blocked_by: []
---

## Problem
Footnote links (`<a href="#fn1">`) render, but clicking one only adds `#fn1` to the URL; the page doesn't move.
`from_html` cleans with `nh3.clean(raw)` on defaults, which drops `id` (and `name`) attributes, so the targets
are gone. Found during T-039 QA (2026-12-28): 28 local articles have in-page `#` links and none of their targets
survive in `content_html`, while `content_raw_html` still has them. Examples: `/articles/1386` (Colin Breck,
`fn1`/`fnref1`), `/articles/1610` (Nabeel Qureshi, Substack `footnote-1`/`footnote-anchor-1`), `/articles/1605`
(METR, `fn:1`/`fnref:1`), `/articles/1900` (METR, heading anchors like `#evolution-of-scope`).

## Goal
Clicking a footnote or in-page heading link scrolls to its target, in the same tab (T-039 keeps `#` links
relative and out of `target="_blank"`), for new and already stored articles.

## Scope (to settle at /plan-ticket)
- Let nh3 keep `id` (and `name` on `<a>`) in `from_html`.
- Re-clean stored articles from `content_raw_html` so the existing ones get their targets back.
- A test that a footnote's `id` survives ingestion.

### Open points (draft, with leans)
1. **Id collisions with the app page.** Feed ids land in the app's DOM (`id="root"`, MUI-generated ids).
   (a) keep ids as-is; (b) prefix them (`id="a-fn1"`) and rewrite `#` hrefs to match at render time. Lean (b) if
   any stored id collides with one the app uses, else (a).
2. **Backfill shape.** (a) an Alembic data migration re-running `nh3.clean` over `content_raw_html`; (b) a
   one-off script / make target. Lean (a): it runs once on every checkout's DB with `make migrate`.
3. **Does DOMPurify keep `id`?** It does by default, but check `SANITIZE_DOM`/named-property clobbering
   (`id="location"` etc.) and set `SANITIZE_NAMED_PROPS` if needed.

## Out of scope
- Footnote popovers or other footnote UI.
