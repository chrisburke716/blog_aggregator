---
id: T-059
title: "Graph view: settle without having to drag a node"
milestone: M13
status: todo
blocked_by: []
---

## Problem
The graph stops moving before it reaches a stable layout. I usually drag a node for a few seconds to get it there.

## Cause (likely, to confirm)
The layout has a "temperature" that cools on a fixed schedule, and dragging a node warms it up again.
`FeedGraph.tsx` uses the library's default cooling.

## Scope
- Slow the cooling (`d3AlphaDecay`) and raise the time limit (`cooldownTime`) to match; tune on real data.
- Check what waits for the layout to stop: `onEngineStop` runs code that would now run later.

## Done when
- [ ] On real data, the graph reaches a stable layout on its own, judged by the user in the walkthrough.

## Open points (settle in /plan-ticket)
1. **Watching it move longer, or computing part of the layout before showing it** (`warmupTicks`)? The second looks
   calmer but delays the first paint. Lean: try both on real data.
