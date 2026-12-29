---
id: T-043
title: "Graph view: hide suggested feeds linked only once"
milestone: —
status: todo
blocked_by: []
---

## Problem
The feed graph (T-034) is crowded with leaf nodes: suggested (candidate) feeds that one article links to once.
They bury the feeds worth looking at.

## Data (local `data/app.db`, 2026-12-28)
Same edges as `FeedRepo.citation_edges` (weight = distinct linking articles). 13 followed feeds,
1042 candidate feeds, 1308 edges. Candidates by times cited (sum of incoming weights) and by number of followed
feeds linking to them (sources):

| times cited | 1 source | 2 sources | 3+ sources | total |
|---|---|---|---|---|
| 1 | 732 | — | — | 732 |
| 2 | 100 | 49 | — | 149 |
| 3 | 32 | 20 | 5 | 57 |
| 4 | 9 | 18 | 4 | 31 |
| 5+ | 17 | 20 | 36 | 73 |
| total | 890 | 107 | 45 | 1042 |

- Cited once: 732 (70%). Hiding them leaves 310 candidates.
- Leaves linked more than once from the same feed: 158. Hiding every leaf (1 source) leaves 152 candidates.
- Candidates linked from 2+ followed feeds (152) are the high-signal cases. A feed with 2+ sources is cited at least
  twice, so a "cited > 1" rule can never drop one. Tests should pin that.

## Goal
The graph shows only candidate feeds cited more than once. Followed feeds always show.

## Scope
- Drop candidate nodes with times cited = 1, and their edges, from `GET /api/feeds/graph`.
- Followed feeds stay even when nothing cites them.
- Tests: a candidate cited once is hidden; one cited twice by the same feed is kept; one cited by two followed feeds
  is kept; a followed feed with no citations is kept.

### Draft points (settle in the plan)
1. **Rule.** (a) times cited ≥ 2; (b) sources ≥ 2, so every leaf goes regardless of count (152 left).
   Lean (a) for now. Revisit (b) if 310 is still too crowded.
2. **Where.** (a) filter in `FeedService.graph` with a fixed threshold; (b) a `min_cited` query param plus a UI
   control. Lean (a). The page has no filter controls and T-034 left filtering out of scope.
3. **Suggestions list.** Leave the candidate list (`/api/feeds/candidates`) as it is. This ticket changes only
   the graph.

## Out of scope
- Graph filter controls, time ranges, clustering.
- Changing the suggestions list or the ranking.
