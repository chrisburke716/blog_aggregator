---
id: T-046
title: "Graph view: followed feeds only"
milestone: —
status: todo
blocked_by: [T-045]
---

## Problem
With suggested feeds hidden, the graph of the 13 followed feeds and the 35 links between them was the clearest
view of how they cite each other in the T-043 playground (2026-12-29), but at today's size it adds little: big
dots spaced evenly. It should pay off as more feeds are followed.

## Goal
A way to see only followed feeds and the links between them, laid out so who cites whom is readable.

## Scope
- A toggle on `/graph` (in the URL, per the frontend rules) to hide suggested feeds.
- Sizes and forces that suit a small graph (the T-045 settings make dots too big and too even here).

### Draft points
1. **When.** Lean: wait until there are noticeably more followed feeds (around 25+), then decide whether it is
   still worth it.

## Carried over
- From T-045: the radius and link-width rules are in `frontend/src/features/feeds/graphStyle.ts`, the force values
  (charge −80 / `distanceMax` 400, link 120 between followed feeds, 8 to suggested, collision radius + 1) in
  `FeedGraph.tsx`'s force effect. They were tuned for ~460 nodes; the followed-only view needs its own.
