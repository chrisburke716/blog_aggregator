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
