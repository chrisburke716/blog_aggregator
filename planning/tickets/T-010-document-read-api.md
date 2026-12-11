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
