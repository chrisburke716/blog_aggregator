---
id: T-034
title: "Feed citation graph"
milestone: M7
status: done
blocked_by: []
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

## Plan

Real data today (main's DB snapshot): 11 followed feeds, 299 candidates, 1959 resolved article links, of which 1330
are a feed linking to itself (left out). That leaves roughly 300 nodes and 360 edges: one unpaginated response
and a canvas graph handle it without paging or sampling.

1. **Repo + service: the graph query.** `repos/feed.py` gets `citation_edges()`: one grouped query over
   `document_link` (status `article`) joined to the linking and the linked document, returning
   `(from_feed_id, to_feed_id, articles)` with `articles` = distinct linking documents. Leaves out self-links,
   linking feeds that aren't followed (`active`/`paused`, as `cited_by` does) and linked feeds that are
   `removed`. `services/feed.py` gets `FeedService.graph()` returning a `FeedGraph(nodes, edges)` dataclass:
   nodes are the feeds on at least one edge (loaded in one `select ... where id in`), each with
   `cited` = the sum of its incoming edge weights.
   Tests (temp SQLite, built with existing factories):
   - two articles of feed A linking to articles of candidate B give one edge A→B with weight 2;
   - one article linking twice to B's articles counts once on that edge;
   - an article linking to its own feed's article adds no edge and no node;
   - links that are not `article` status (pending, no_feed, ...) add nothing;
   - a removed feed's links add no edge, and links into a removed feed add no edge;
   - a followed feed linking to another followed feed gives an edge, and both nodes are followed;
   - a node's `cited` is the sum of its incoming weights; a feed with only outgoing edges has `cited` 0;
   - a feed with no edges isn't a node; no links at all gives empty nodes and edges.
2. **API: `GET /api/feeds/graph`.** `api/schemas/feed.py`: `FeedGraphNode` (`id`, `title`, `site_url`,
   `status`, `cited`) and `FeedGraphEdge` (`source`, `target`, `articles`), wrapped in `FeedGraphResponse`
   (`nodes`, `edges`). The route is declared before `/feeds/{feed_id}` so `graph` isn't read as an id.
   Then `make gen-api`.
   Tests: the endpoint returns the nodes and edges from step 1's setup in the response shape; `/api/feeds/graph`
   is not swallowed by `/api/feeds/{feed_id}` (no 422).
3. **FE data hook + graph page.** `npm i react-force-graph-2d`. `api/feeds.ts`: `feedKeys.graph` and
   `useFeedGraph()`; follow and remove invalidate `feedKeys.all` already, so the graph refreshes after them.
   New route `routes/graph.tsx` at `/graph`, registered in `router.ts`, with a "Graph" link in the app bar.
   `features/feeds/FeedGraph.tsx` wraps `ForceGraph2D`: node colour from the theme (followed = primary,
   candidate = a secondary/grey tone), node size by `cited` (sqrt scale so one big hub doesn't swamp the rest),
   link width by `articles`, directional arrows, the feed title as the hover label, click a node →
   `navigate({ to: '/feeds/$feedId' })`. The canvas sizes to its container (width from a `ResizeObserver` in an
   effect: an outside-React browser API, with cleanup). A short legend (followed / not followed, size = times
   cited) above the canvas.
   Tests (MSW + `renderRoute('/graph')`; `ForceGraph2D` is mocked with `vi.mock` to a stub that renders one
   button per node calling `onNodeClick`, because jsdom has no canvas):
   - loading shows a skeleton; an API error shows an Alert whose Retry refetches;
   - no edges shows "No feed links yet: they appear after the link pass resolves articles of feeds you follow.";
   - data passes every node and edge to the graph, followed and candidate nodes get different colours;
   - clicking a node opens that feed's page;
   - the app bar's Graph link opens `/graph`.
4. **Verify.** `make check`; look at the page in the browser against the real DB (layout, colours, that ~300
   nodes settle and stay responsive); bundle size note in the build log.

User-visible: the Graph page and its app-bar link (steps 3). Steps 1-2 are visible only through the API.
Resolves no open `Q-`/`D-`. No architecture exceptions needed (router → service → repo, sync, no new storage).

### Open points
1. **Which feeds appear.** (a) only feeds on at least one edge; (b) every followed feed plus every candidate,
   isolated ones floating free. **Recommend (a):** a candidate always has an incoming edge anyway, so (b) only
   adds followed feeds that link nowhere yet, as dots that say nothing.
   *Settled 2026-12-24: (a), only feeds on at least one edge.*
2. **What "times cited" counts** (node size). (a) linking articles (sum of incoming edge weights); (b) distinct
   followed feeds citing it (the sidebar's `cited_by`). **Recommend (a):** matches the ticket's "how often" and
   the edge weights; with only 11 followed feeds, (b) leaves almost every candidate at 1 and the sizes flat.
   *Settled 2026-12-24: (a), linking articles.*
3. **Where the page lives.** (a) a "Graph" link in the app bar at `/graph`; (b) a link from the Feeds sidebar.
   **Recommend (a):** it is its own full-width page, not a list beside the sidebar.
   *Settled 2026-12-24: (a), app bar at `/graph`.*
4. **Labels.** (a) title on hover only; (b) also draw titles on the canvas for followed feeds (11 labels).
   **Recommend (b):** without them you can't tell which hub is which without hovering each one; candidates stay
   hover-only so 300 labels don't pile up.
   *Settled 2026-12-24: (b), followed feeds labelled on the canvas, candidates on hover.*
5. **Keyboard access.** The canvas is mouse-only, which breaks the frontend rule that everything works with the
   keyboard. (a) accept it for this page and say so in the PR; (b) add a "Most cited" list of feed links under
   the graph as the keyboard path. **Recommend (a):** every feed on the graph is already reachable from the
   sidebar and Suggested feeds, so (b) is a second view of the same data; log it as a known exception.
   *Settled 2026-12-24: (a), accepted exception, noted in the PR and the frontend skill.*

*Go-ahead 2026-12-24*

## Build log
**Step 1** Red: the 4 new repo and service tests failed with `AttributeError` (no `citation_edges` / `graph`).
Built `FeedRepo.citation_edges()` (one grouped query) and `FeedRepo.list_by_ids()`, `FeedService.graph()` →
`FeedGraph(nodes: GraphNode(feed, cited), edges)`. The plan's eight behaviours are covered by four tests
(two repo tests for edges and their exclusions, two service tests for nodes and the empty graph). Deviation:
the repo returns plain `(int, int, int)` tuples with a `cast`: `document.feed_id` is nullable in the model,
but the inner joins rule out None.

**Step 2** Red: `GET /api/feeds/graph` returned 422 (read as `/feeds/{feed_id}`). Added `FeedGraphNode`
(fields read from `GraphNode.feed` via `AliasPath`), `FeedGraphEdge`, `FeedGraphResponse` and the route,
declared before `/feeds/{feed_id}`. The same test covers the route-order check. `make gen-api` run.

**Step 3** Red: the 7 new `routes/graph.test.tsx` tests failed (no Graph link, no `/graph` route). Built
`useFeedGraph` + `feedKeys.graph`, `routes/graph.tsx` (four states), `features/feeds/FeedGraph.tsx` and the app-bar
link. Deviations: (1) the library's hover tooltip renders a string label as DOMPurify-sanitized HTML, so titles
are HTML-escaped to stay text (one more test: a title with markup shows as text); (2) the graph data is copied
in a `useMemo`, because the library mutates it and restarts the layout whenever the object changes (a resize
would otherwise reset the layout); (3) candidates use the theme's secondary colour; (4) jsdom has no
`ResizeObserver`, so `test/setup.ts` stubs it.

**Step 4** `make check` green (343 backend, 195 frontend). Real DB (main's snapshot): `graph()` gives 310 nodes and
360 edges in 141 ms. Bundle: main chunk 953 kB → 1,159 kB (+205 kB, +70 kB gzip). Vite's 500 kB warning
was already firing before this change, so no lazy loading: a local single-user app; worth a code-split ticket
if load time ever matters. The visual check (layout, colours, ~300 nodes settling) is left to `/qa` and the
walkthrough against the real DB.

## Review
`/multi-review` on PR #35 (bugs, ponytail, spec, frontend). Ponytail: no findings. Verdict: ready after fixes.

Fixed:
- Frontend skill now records the `/graph` keyboard exception (open point 5 said it would) [spec].
- Canvas box gets `role="img"` and an `aria-label` pointing to the sidebar [frontend].
- `zoomToFit` once, when the layout first settles, so all ~310 nodes start in view; later settles (after a
  drag) don't refit [frontend].
- Dropped `overflow: hidden`, which clipped the hover tooltip at the edges [frontend].
- Feed name falls back with `||`, so an empty-string title shows the site URL; test added (red with `??`) [bugs].
- Links `grey[400]` → `grey[500]` for contrast [frontend].
- `citation_edges` orders by (from, to) so the API's edge order is stable [bugs].
- Guard comments: route order before `/feeds/{feed_id}` [spec]; why the markup test expects an escaped name
  [frontend].

Dropped:
- Lazy-load the graph route [bugs]: already decided in the build log (Vite's size warning predates this
  change; local single-user app).

## Lessons
- Read a canvas or graph library's tooltip and label path before planning: `react-force-graph-2d` renders label
  strings as HTML, which turned "hover label" into an escaping decision the plan didn't see.
- Zoom-to-fit, tooltip clipping and link contrast are things only a browser shows; for any canvas view,
  plan a visual check step with the real DB before review, not after.

## Manual QA
Run from this worktree (`make dev` + `make dev-fe` print their URLs). The worktree's `data/app.db` is a copy of
main's, with ~300 linked feeds. `/qa` runs on a copy of it (the fixtures have no links).

### Walkthrough
1. [x] Click **Graph** in the app bar. Expected: "Feed graph" heading, a legend (Followed / Not followed, "Size:
   times cited · Line: linking articles") and a graph that settles and zooms to show every node.
2. [x] Look at the graph. Expected: your followed feeds are blue with their titles drawn under them; suggested
   feeds are a second colour, bigger the more they are cited; arrows point from the citing feed to the cited one.
3. [x] Hover a small unlabelled node. Expected: its title shows in a tooltip.
4. [x] Scroll to zoom and drag the background or a node. Expected: it pans, zooms and moves without resetting.
5. [x] Click a suggested feed's node. Expected: its feed page opens ("Suggested feed: not followed").

### /qa checks
/qa run 2026-12-24 at 5f9326f (QA stack on a copy of the worktree DB; check 2 on the fresh empty DB first):
1. [x] `curl /api/feeds/graph` on the real DB copy: 200; every edge's `source` and `target` is a node id; no edge
   has `source == target`; every node's `cited` equals the sum of `articles` on its incoming edges. (QA: 200, 310 nodes / 360 edges; all edge ends are node ids, 0 self-edges, every `cited` = sum of incoming `articles`; node keys cited/id/site_url/status/title, edge keys articles/source/target)
2. [x] `/graph` with an empty DB: "No feed links yet: …", no canvas. (QA: API `{"nodes":[],"edges":[]}`; page shows the sentence, 0 canvases; 2-empty.png)
3. [x] `/graph` with the graph endpoint stubbed to 500: "Couldn't load the feed graph (500)" with Retry; Retry
   loads the graph once unstubbed. (QA: stubbed 500 showed "Couldn't load the feed graph (500)" + Retry; after unstubbing, Retry drew the canvas; only console errors are the two stubbed 500s; 3-error.png)
4. [x] Real data: ~300 nodes render on the canvas in view after settling, legend colours match the node colours,
   followed-feed labels are readable; no console errors. (needs you: all nodes in view, legend colours rgb(31,111,107)/rgb(181,100,60) match the drawn nodes, no console errors. But (a) zoom-to-fit only fires when the library's cooldown ends, ~15 s after load: until then the graph fills about a third of the box, then it jumps to fill it; (b) some followed labels are partly covered by neighbouring candidate nodes ("Register Sp…", "Eugene Ya…"). Acceptable, or fit sooner (e.g. lower `cooldownTicks`) and draw labels above nodes?; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-3/screens/4-real.png, /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-3/screens/4b-after-fit.png)
5. [x] Clicking a node in the headless browser navigates to `/feeds/<id>`. (QA: clicked a candidate-coloured pixel → /feeds/96, heading "Grab Tech", "Suggested feed" line present; 5-click.png)
6. [x] Resize the window narrower: the canvas follows its box width (no horizontal scrollbar). (QA: at 800px viewport canvas 752px = box 752px, scrollWidth 800 = innerWidth; 6-narrow.png)
7. [x] Remove a followed feed via `DELETE /api/feeds/<id>`, reload `/graph`: it and its outgoing edges are gone. (QA: DELETE /api/feeds/5 (Ahead of AI, 10 outgoing edges) → 204; graph 310→302 nodes, 360→350 edges, feed 5 absent, 0 edges from it)

Check 4 accepted by the user 2026-12-27 as is: zoom-to-fit lands ~15 s after load (the library's cooldown), and a
few followed-feed labels are partly covered by neighbouring nodes. Not carried over; revisit only if it bothers.

Explainer: ~/explainers/2026-12-24-T-034-feed-graph.html at 9a7eb30
