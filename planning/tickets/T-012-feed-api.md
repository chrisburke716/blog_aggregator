---
id: T-012
title: "Feed service + API: add / list / remove"
milestone: M3
status: todo
blocked_by: [T-009]
---

## Scope
- `POST /feeds` with URL; discover feed URL from a site URL if given a homepage
- Validate by fetching once; trigger initial ingestion
- `GET /feeds`, `DELETE /feeds/{id}` (decide: keep or delete its documents?)
- Optional: OPML import for "start from current feeds I'm following"

## Carried over
- From T-008: "remove feed" is a soft delete (`status=removed`, stops polling, articles kept); never
  hard-delete a feed (`document.feed_id` is `ON DELETE RESTRICT`). Adding a URL that matches a removed feed
  flips that row back to `active`, and its old articles reappear.
- From T-011: `POST /api/feeds/refresh` refreshes active feeds one after another inside the request (30s timeout
  each; `# shortcut:` in `services/ingestion.py`). Move to the thread pool (or a background job) once feeds grow.
