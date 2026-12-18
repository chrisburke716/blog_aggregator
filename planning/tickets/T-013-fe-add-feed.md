---
id: T-013
title: "FE: manage feeds + filter by feed"
milestone: M3
status: todo
blocked_by: [T-011, T-012]
---

## Scope
- Add-feed dialog, feed list with remove
- Filter article list by feed

## Carried over
- From T-012: `POST /api/feeds` returns 201 for a new feed and 200 for one already followed (say "already
  following"); a removed feed re-added comes back with its articles. `GET /api/feeds` lists the feeds I follow
  (not removed, not candidates), the same feeds whose articles the list shows; use it for the feed filter.
