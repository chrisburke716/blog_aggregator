---
id: T-010
title: "Document read: repo + service + API"
milestone: M2
status: todo
blocked_by: [T-008]
---

## Scope
- `GET /documents` (paginated, newest first, optional `feed_id` filter)
- `GET /documents/{id}` (full content)
- Response schemas designed for list vs detail (list excludes full content)

## Carried over
- From T-008: list only documents whose feed is `active` or `paused`; articles of `removed` feeds stay in the
  DB but are hidden from the list and the feed filter. (Saved/rated ones will show in the library later.)
