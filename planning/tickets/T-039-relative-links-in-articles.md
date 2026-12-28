---
id: T-039
title: "Relative links and images in article bodies point at the app"
milestone: —
status: todo
blocked_by: []
---

## Problem
Found 2026-12-27 on `/articles/1885` (lucumr). The feed's HTML uses root-relative hrefs
(`/2026/12/13/a-language-for-nobody/`). `content_html` is stored as the feed sends it (`ingestion/content.py`
only runs `nh3.clean`) and rendered on `localhost:5173`, so the browser resolves those links against the app:
`http://localhost:5173/2026/12/13/a-language-for-nobody/`, which doesn't exist. Relative `<img src>` breaks the
same way. On 2026-12-27, 51 local articles had a relative `href` or `src` (25 with `src`).

Link extraction is not affected: `ingestion/links.py` already resolves hrefs against the article URL (T-031).

## Goal
Every link and image in an article body points at the original site. Links stay external: an article in the
DB is reached through the page's Links / Linked from lists, not by rewriting body links (settled 2026-12-27).

## Scope (to settle at /plan-ticket)
- Resolve relative `href` and `src` against the document's `url` when rendering (`ArticleContent.tsx`, after
  DOMPurify, with `new URL(value, documentUrl)`). In-page `#` links (footnotes) stay as they are.
- Tests: a root-relative link, a path-relative link and a relative image render absolute; a `#` link doesn't.

### Open points (draft, with leans)
1. **Where to resolve.** (a) Frontend at render time; (b) backend at ingestion (`from_html`, nh3
   `attribute_filter` with `urljoin`), plus a backfill of stored `content_html`. **Lean (a)**: it fixes every
   stored article with no data migration and keeps one place that prepares article HTML for display.
2. **`srcset`** on images (a list of URLs). Resolve it too, or leave it. **Lean: resolve it** if any stored
   article has a relative one; check at planning.

## Out of scope
- Rewriting body links to in-app `/articles/N` pages.
