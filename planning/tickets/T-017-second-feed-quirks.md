---
id: T-017
title: "Second feed: hamel stubs extraction + Blogger backfill"
milestone: M3
status: todo
blocked_by: [T-009]
---

## Scope
- Full-text extraction (trafilatura) for `stub` documents whose URL is a real article (architecture.md
  "Ingestion flow"); `extracted` or `failed`.
- Blogger pagination backfill (`?start-index=N&max-results=150`, cursor in `feed.backfill_state`).
- Ingest hamel.dev end to end with its site-URL stubs (T-003 findings).

## Carried over
- From T-009: stubs are stored with `content_status=stub` and the summary as excerpt; nothing extracts them yet.
- From T-009 review: RSS feeds that put the whole post in `<description>` (feedparser `summary`) are stored as
  `stub` because only `content`/`content:encoded` counts as full. Decide how to tell a full description from a
  teaser before ingesting a second RSS feed.
- From T-009 review: the dedupe fallback relies on the feed's site URL. With no channel `<link>`, link-out stubs
  that share one guid/link would collapse into one document.
- From T-012: `POST /api/feeds` creates feeds with `adapter=generic`; detect the adapter (Blogger URL pattern)
  when a feed is added, in `FeedService.add`.
- From T-009: the service always uses the generic adapter (`# shortcut:` in `services/ingestion.py`); dispatch
  on `feed.adapter` when the blogger adapter lands.
- From T-011: murat (Blogger) posts write math as LaTeX that the site renders with MathJax; the article page
  shows raw `$...$`. Runs of `<br>` in Blogger HTML leave large gaps on the article page. Decide whether to
  render math (e.g. KaTeX) and collapse `<br>` runs at ingestion or display.
