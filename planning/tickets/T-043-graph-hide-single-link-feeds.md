---
id: T-043
title: "Graph view: hide suggested feeds linked only once"
milestone: —
status: done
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

## Plan
Backend only; no schema, API shape or frontend change. User-visible: the `/graph` page shows fewer suggested
feeds (~310 instead of ~1040 on local data) and the edges to the hidden ones are gone.

1. **Filter in `FeedService.graph`** (`services/feed.py`), fixed threshold, no query param (draft point 2a).
   After summing `cited` from `citation_edges`, drop `candidate` feeds with `cited < 2` and every edge into them.
   Every followed (`active`/`paused`) feed is a node, linked or not (point 3), so `list_by_ids` gives way to a
   followed-feeds query plus the kept candidates. Tests (`tests/services/test_feed_service.py`), written first:
   - a candidate cited once is not a node and its edge is gone;
   - a candidate cited twice by the same followed feed is kept, with its edge;
   - a candidate cited once each by two followed feeds is kept (pins that a 2-source feed can't be dropped);
   - a followed feed that cites only a dropped candidate, and nothing cites, is still a node with `cited` 0;
   - a followed feed with no links at all is a node with `cited` 0 (replaces T-034's "lonely feed is not a node");
   - with no links, the graph has the followed feeds and no edges (replaces T-034's "empty graph" test);
   - removed feeds are not nodes.
   The page's empty state keys on `edges`, so it still shows with no links; no frontend change.
2. **Docs.** `docs/architecture.md` graph paragraph: nodes are every followed feed plus candidates cited at least
   twice. Decision log rows for the rule and for followed feeds (amends T-034's "only feeds on an edge").

Resolves no `Q-`/`D-`. Suggestions list (`/api/feeds/candidates`) unchanged (draft point 3).

### Open points
1. **Rule.** (a) times cited ≥ 2 (310 candidates left); (b) 2+ distinct followed sources (152 left).
   **Recommend: (a)**, as the ticket leans: keeps feeds one blog keeps coming back to; revisit (b) if still crowded.
   Data on 2026-12-29 (grown since the ticket): 1213 candidates; (a) leaves 385 and 722 edges, (b) 204 and 541.
   User asked for a mock of both on real data before deciding (scratchpad `t043-mock.html`).
   *Settled 2026-12-29: (a), candidates cited at least twice.*
2. **Where.** (a) fixed threshold in `FeedService.graph`; (b) `min_cited` query param + UI control.
   **Recommend: (a)**: the page has no filter controls and T-034 kept filtering out of scope.
   *Settled 2026-12-29: (a), fixed threshold in `FeedService.graph`.*
3. **Which followed feeds show.** T-034 decided "only feeds on at least one edge", so a followed feed with no links
   at all is not on the graph. Options: (a) a followed feed on the graph before filtering stays, even if all its
   edges went to dropped candidates (it then shows as an isolated dot); lonely followed feeds stay hidden as in
   T-034; (b) apply "on at least one edge" after filtering, so such a feed disappears too; (c) show every followed
   feed, lonely ones included (changes T-034's decision and its tests).
   **Recommend: (a)**: matches "followed feeds stay even when nothing cites them" without reopening T-034; the
   empty state ("No feed links yet") still shows only when there are no links at all.
   *Settled 2026-12-29: (c), show every followed feed. Amends T-034's "only feeds on at least one edge".*

No architecture exceptions needed.

*Go-ahead 2026-12-29*

## Build log
**Step 1** Tests first in `tests/services/test_feed_service.py`: red run 2 failed for the right reason (the
candidate cited once was still a node; the unlinked paused feed was missing). T-034's "lonely feed is not a node"
and "no links is empty" tests folded into `test_graph_shows_every_followed_feed_linked_or_not`. `FeedService.graph`
now takes followed feeds from `list_excluding` plus candidates with `cited >= 2` from `list_by_ids`, and drops edges
into hidden candidates. The API graph test failed next, as expected: its unlinked "Quiet" feed is now a node;
updated it.

**Step 2** `docs/architecture.md` graph paragraph: the new node rule. Decision log row written at the plan gate.

## Review
`/multi-review` of PR #45 (bugs, ponytail, spec; no frontend reviewer: no `frontend/` changes at review time).
Spec: no findings.

Fixed:
- `routes/graph.tsx` empty state (bugs, ponytail): it keys on `edges`, which are now filtered, so with only
  cited-once links it said "No feed links yet" when links exist. Reworded to "No feed links to show yet: a feed
  appears here once articles from feeds you follow link to it twice", which is true in both cases. Kept the
  `edges` check: keying on `nodes` would draw a canvas of unconnected followed feeds and no explanation.
- `FeedService.graph` (bugs, ponytail): rewrote the followed statuses inline; now `self.list_followed()`.

Dropped:
- Filter edges on both ends (bugs, low): `citation_edges` already limits sources to active/paused feeds, which
  are all nodes, inside one session.
- `kept` treats any non-followed target as a candidate (bugs, nit): `citation_edges` excludes removed targets,
  and `test_graph_shows_every_followed_feed_linked_or_not` pins removed feeds as non-nodes.
- Unconnected followed feeds may drift and shrink `zoomToFit` (bugs, low, unverified): all 13 local followed
  feeds have links today; left to `/qa`'s layout check.

### Lessons
- Changing which nodes or edges the API returns reaches the page's empty state: grep the frontend for checks
  on the response before calling a change "backend only" in the plan.
- The mock from real data (one script, ~5 minutes) settled the rule faster than the counts table; worth offering
  at the plan gate for any visual threshold.

## Manual QA
### Walkthrough
1. [x] Open `/graph` (from the app bar) at this worktree's `make dev-fe` URL. Expected: far fewer orange
   (not followed) dots than before, about 385 on current data, and all 13 followed feeds labelled.
2. [x] Hover a few small orange dots. Expected: each is a feed linked to by two or more articles; none with a
   single link.
3. [x] Click an orange dot. Expected: its feed page opens, with Follow.
4. [x] Open Suggested feeds in the sidebar ("Show all"). Expected: the full list as before, including feeds cited
   once that the graph now hides.

### /qa checks
/qa run 2026-12-29 at 49c8942:
1. [x] `curl /api/feeds/graph` on real data: every `candidate` node has `cited` ≥ 2; every edge's `target` is a
   node; every `active`/`paused` feed is a node. (QA: on a copy of the worktree DB, 200 with 398 nodes = 13 followed + 385 candidates, min candidate `cited` 2, 722 edges, every source and target a node, all 13 active/paused feeds present)
2. [x] `curl /api/feeds/candidates` count matches the DB's candidate feeds (the suggestions list is unchanged). (QA: 1213 items, DB has 1213 `candidate` feeds)
3. [x] With fixture feeds only (`make seed-fixtures`, no links): `/graph` shows "No feed links to show yet: a feed
   appears here once articles from feeds you follow link to it twice." (QA: API returned 3 paused nodes, 0 edges; page shows the sentence, console clean; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-2/screens/3-empty.png)
4. [x] `/graph` on real data: the canvas fits the window, the linked cluster isn't shrunk to a speck by
   unconnected dots, no console errors. (QA: 1400x900, cluster fills about a third of the canvas, all followed feeds labelled and linked, none unconnected on this data; console clean; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-2/screens/4-graph.png)


/qa re-run 2026-12-29 at edf631a (after merging main, with T-036/T-037/T-041): all 4 pass. Real-data copy
(migrated): 13 followed + 397 candidates (min `cited` 2), 747 edges, all endpoints are nodes; candidates list 1254 =
DB's 1254; empty-state text shown on fixtures; canvas fits, console clean.

Explainer: ~/explainers/2026-12-29-T-043-graph-hide-single-link-feeds.html at 5f49977 (PR diff unchanged by the main merge; content still current)

## Carried over
- Graph readability (still crowded at ~400 nodes and growing): T-045 (collision, log sizes, edges by kind,
  hover highlight, zoomed labels, force tuning for clusters). Followed-only view: T-046.

