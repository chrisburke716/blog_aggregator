---
id: T-019
title: "Scheduled polling + parallel refresh"
milestone: M3
status: todo
blocked_by: []
---

## Scope
- Poll active feeds on a schedule (Q-08 put scheduling in M3), replacing the fixed `STALE_AFTER` startup
  catch-up interval.
- Refresh feeds in parallel on the thread pool (architecture.md) instead of one after another.

## Carried over
- From T-011 (via T-012): `POST /api/feeds/refresh` refreshes active feeds one after another inside the request
  (30s timeout each; `# shortcut:` in `services/ingestion.py`).
- From T-017: Blogger backfill (`POST /api/feeds/{id}/backfill`) is started by hand only. Run unfinished
  backfills (`backfill_state.done` not set) automatically, outside the normal refresh.
- From T-018: `POST /api/feeds/import` adds feeds one after another inside the request (each a discovery fetch
  plus a refresh, 30s timeout each; `# shortcut:` in `services/feed.py`). Parallelize it with the same pool.
- From T-017: extraction of new teaser stubs fetches each article page inside the refresh (30s timeout each).
