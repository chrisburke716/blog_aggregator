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
