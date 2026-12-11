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
