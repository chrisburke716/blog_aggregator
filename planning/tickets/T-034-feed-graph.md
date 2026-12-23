---
id: T-034
title: "Feed citation graph"
milestone: M7
status: todo
blocked_by: [T-032]
---

## Goal
A graph of which feeds cite each other and how often. Lower priority: build after T-033 when wanted.

## Scope
- `GET /api/feeds/graph`: nodes (followed and candidate feeds, with status and times cited) and edges
  (linking feed → linked feed, weight = number of linking articles). Built from `document_link`, no new storage.
  A feed's links to itself are left out.
- A graph page: force-directed layout with `react-force-graph-2d` (new frontend dependency, canvas, d3-force).
  Followed and candidate feeds in different colours, node size by times cited, edge width by weight. Clicking a
  node opens the feed's page.

## Out of scope
- Filtering, time ranges, clustering.
