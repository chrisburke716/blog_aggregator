---
id: T-045
title: "Graph view: readable at ~400 nodes"
milestone: —
status: todo
blocked_by: []
---

## Problem
After T-043 the graph has ~400 nodes and ~750 edges, and it grows by tens of feeds a month. Big suggested
dots stack on top of each other and are hard to tell apart even on hover. The 35 links between followed feeds
disappear under the grey links to suggested feeds.

On 2026-12-29 a playground on real data (`~/explainers/2026-12-29-graph-playground.html`: real data inlined, outside the repo) tried
eight ideas. The user kept five and rejected two: grouping suggested feeds into one bubble per set of citing feeds
(hides the individual feeds) and pinning followed feeds on a ring (too rigid). The followed-only toggle moves to
T-046.

## Goal
The `/graph` page stays readable as it grows: no stacked dots, links between followed feeds stand out, and
hovering a feed shows what it connects to. The visual clusters (suggested feeds grouped around the 2-3 followed
feeds that cite them) stay visible.

## Scope
All in `frontend/src/components/FeedGraph.tsx` (no API change):
- **No overlap:** a collision force sized to each dot's drawn radius.
- **Smaller big dots:** size by the log of times cited, capped, for followed and suggested feeds.
- **Edges by kind:** followed→followed teal, thicker, drawn on top; followed→suggested faint grey, no arrow.
- **Hover highlights neighbours:** the hovered feed, its neighbours and its edges stay; the rest fades. Click
  pins the highlight (another click or the background clears it); a pinned feed still opens its page somehow
  (see draft point 2).
- **Labels when zoomed in:** suggested feeds get their name past about 2.5x zoom.
- Update the legend line ("Size: times cited · Line: linking articles") to match.

### Draft points (settle in the plan)
1. **Clustering vs even spacing.** With collision on, followed feeds spread evenly and suggested dots fill
   the gaps, so the clusters T-034 showed are weaker. Tune charge strength / `distanceMax`, link distance (shorter
   for followed→suggested) and collision padding to bring them back. Lean: try a few settings in the playground
   and pick with the user before building.
2. **Click: pin or open.** T-034 made click open the feed page. Options: (a) click pins, double-click or a link
   in the hover card opens; (b) click opens as now, hover-only highlight with no pin. Lean (b) unless pinning
   proves needed: it keeps T-034's behavior and the canvas stays mouse-only either way.
3. **Hover card.** The playground's card showed "suggested · cited N · M sources". Keep the native tooltip
   (name only) or add the counts? Lean add the counts: they explain why a feed is on the graph.
