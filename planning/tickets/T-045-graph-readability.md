---
id: T-045
title: "Graph view: readable at ~400 nodes"
milestone: —
status: in-progress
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

## Plan
Frontend only: `frontend/src/features/feeds/FeedGraph.tsx`, plus a new `graphStyle.ts` beside it for the pure
sizing/styling helpers (keeps the component under ~150 lines and testable without a canvas). No API change:
"M sources" is counted from the edges on the client. Collision uses `forceCollide` from `d3-force-3d`, which
`react-force-graph-2d` already ships and types; it becomes a direct dependency (`^3`, the version already
installed) instead of a hand-written O(n²) loop. Everything below is user-visible on `/graph`; jsdom can't see
the canvas, so tests cover the helpers and what the route-test stub can read from the library's props
(colors, widths, arrows, link order, labels, hover and click handlers), and Manual QA covers the drawing.

1. **Sizes** (`graphStyle.ts`, `graphStyle.test.ts`): one `radius(node)` for drawing, pointer area and
   collision: grows with the log of times cited, capped.
   Tests: a feed cited more is bigger; a feed cited 1000 times is no bigger than the cap; a never-cited
   followed feed still gets the minimum size.
2. **Edges by kind** (`graphStyle.ts`, `FeedGraph.tsx`, `routes/graph.test.tsx`): an edge into a followed
   feed is drawn in the followed colour (theme primary), thicker, with an arrow, after all others (on top); an
   edge into a suggested feed is faint grey, width by articles, no arrow.
   Tests (stub extended to list links with their colour/width/arrow): a followed→followed link gets a
   different colour from a followed→suggested one and an arrow, the other none; followed→followed links come
   last in the data the graph gets.
3. **Hover highlights neighbours** (`graphStyle.ts` `neighbours(graph)`, `FeedGraph.tsx`): hovering a feed
   keeps it, its neighbours and its own edges at full strength and fades the rest; leaving clears it. Nodes
   are drawn fully by us (`nodeCanvasObjectMode` 'replace' + `nodePointerAreaPaint` with the same radius) so
   faded ones can be dimmed. Click pins, double-click opens (open point 2).
   Tests: `neighbours` maps each feed to itself plus both ends of its edges; in the route test, hovering a feed
   fades links that don't touch it and leaves its own links coloured, and leaving clears it; a click pins (the
   fade stays after the mouse leaves and doesn't follow hover elsewhere) and doesn't navigate; clicking the
   pinned feed again or the background unpins; a double-click opens the feed's page.
4. **Hover card** (open point 3): the tooltip shows the name and "followed|suggested · cited N · M sources"
   (M = distinct feeds linking to it), title still HTML-escaped.
   Tests: the stub's label for the fixture's candidate reads "suggested · cited 4 · 1 source"; the markup
   title test still passes.
5. **No overlap + clusters** (`FeedGraph.tsx`): collision force sized to `radius + padding`; charge,
   `distanceMax` and link distances (shorter for followed→suggested) tuned per open point 1, set through the
   graph ref in an effect (syncing a third-party widget). Not testable in jsdom; checked in the browser on real
   data (the worktree's copy of main's DB) and in Manual QA.
6. **Labels when zoomed** (`graphStyle.ts` `showsLabel(node, scale, focused)`): followed feeds always; suggested
   feeds past 2.5x zoom, and the hovered feed's neighbours; never faded ones.
   Tests: the three cases of `showsLabel`.
7. **Legend** (`FeedGraph.tsx`): "Size: times cited · Line: linking articles" becomes a line that matches:
   size by times cited, a followed-colour swatch "Between followed feeds", a grey one "To suggested feeds",
   "Hover a feed to see its links · click to pin · double-click to open".
   Tests: the legend text in the route test.
8. **Verify**: `make check`; look at `/graph` on real data in the browser.

### Open points
1. **Clustering vs even spacing.** Options: (a) extend the playground (outside the repo) with sliders for
   charge, link distances and collision padding, and you pick values before I build; (b) I start from the
   playground's settings with a shorter followed→suggested link (charge −30, `distanceMax` ~300, link 30 /
   15, padding 1), tune on real data during the build, record the values in the build log, and you judge the
   clusters in the walkthrough, re-tuning there if they're weak.
   **Recommend (b):** the numbers are cheap to change after the walkthrough, and the real app is a better
   judge than a second playground.
   *Settled 2026-12-29: (b).* Start from the playground's settings, tune on real data, log the values; the
   user judges the clusters in the walkthrough.
2. **Click: pin or open.** (a) click pins the highlight, double-click opens the page; (b) click opens the
   page as T-034 made it, highlight is hover-only, no pin.
   **Recommend (b):** keeps T-034's behaviour; at ~400 nodes hover is enough to read a feed's links, and
   pinning can come later if you miss it.
   *Settled 2026-12-29: (a), click pins.* Click a feed: its highlight stays after the mouse leaves (hover
   on other feeds doesn't move it). Click it again or the background: unpinned. Click another feed: that one
   is pinned. Double-click a feed: opens its page. The library has no double-click callback and fires clicks
   on `pointerup` (no `detail` count), so a second click on the same feed within 400 ms counts as a
   double-click. The legend says so ("Hover a feed to see its links · click to pin · double-click to open").
3. **Hover card.** (a) name only, as now; (b) name plus "suggested · cited N · M sources" in the same native
   tooltip. **Recommend (b):** the counts say why a feed is on the graph, and they come from data already loaded.
   *Settled 2026-12-29: (b).*

No architecture exceptions needed. No `Q-`/`D-` questions touched; `blocked_by` is empty.

*Go-ahead 2026-12-29*

## Build log
Red run (tests written first for steps 1-4, 6, 7): `graphStyle.test.ts` failed to load (no `graphStyle.ts`);
`routes/graph.test.tsx` 13 of 14 failed: feeds not found by the new `name<br>counts` label, no legend text,
no link colours/arrows (only "shows Retry" passed, by not reaching the graph).

**Step 1** `radius(cited)` in `graphStyle.ts`: 4 + 2·log2(1 + cited), capped at 14; used for drawing, the
pointer area and collision. 3 tests.

**Step 2** Edges into followed feeds: primary colour, width 1 + √articles, arrow 4, sorted last. Edges into
suggested feeds: grey at 35% alpha, width √articles / 2, no arrow. The library replaces `source`/`target` with
node objects once it starts, so each link copy keeps `from`/`to` ids and a `toFollowed` flag.

**Step 3** Hover and pin: `neighbours(edges)` in `graphStyle.ts`; nodes drawn in `replace` mode with a matching
`nodePointerAreaPaint`. Faded nodes and links use grey at 8% alpha. Click pins (toggles), background click
unpins, a second click on the same feed within 400 ms opens it. Route-test stub now lists links with their
colour/width/arrow and wires hover and background click. Deviation: the stub doesn't fire mouseleave when the
pointer moves to its background button, so the unpin test unhovers first (on the canvas a background click is
never over a feed).

**Step 4** Tooltip: `name<br>followed|suggested · cited N · M sources`, M = distinct linking feeds, counted from
the edges in the component's memo.

**Step 6** `showsLabel(node, scale, focus)`: with a highlight, exactly the highlighted feed and its neighbours;
otherwise followed feeds always, suggested past 2.5x zoom. 3 tests.

**Step 7** Legend moved to `GraphLegend.tsx` (keeps `FeedGraph.tsx` under 150 lines): node swatches, two line
swatches, "Size: times cited · Hover a feed to see its links · click to pin · double-click to open".

**Step 5** Forces tuned on the worktree's copy of main's DB (461 feeds, 843 links; 202 of 448 suggested feeds
have one citing feed), headless screenshots after 25 s:
- Playground start (charge −30, `distanceMax` 300, links 30/15, radius 4 + 2·log2): one even ball, no clusters.
- Charge −60 / 200, links 80/15: still a ball; dots too big for the link length, so collision packs them.
- Charge −40 / 150, links 120/10, radius 3 + 1.5·log2 (cap 12): ball with clusters only at the edges.
- **Kept:** charge −80, `distanceMax` 400, link distance 120 between followed feeds and 8 to suggested ones,
  collision radius + 1, radius 3 + 1.5·log2(1 + cited) capped at 12. Each followed feed gathers its own
  cluster (Lil'Log, Armin Ronacher, Metadata, Simon Willison's weblog); suggested feeds cited by several sit
  between them.
Found on real data, not in the plan: the Simon Willison TIL → weblog edge carries hundreds of articles and
drew as a wide band, so widths are capped (`linkWidth`: followed 1 + log2(articles) up to 4, suggested
√articles / 2 up to 1.5; one test). And labelling every neighbour of a pinned hub at fit zoom piled ~100
names on top of each other, so step 6 changed: with a highlight, the highlighted feed is always labelled,
faded feeds never, and its neighbours follow the normal rule (followed always, suggested past 2.5x). Hover,
pin (survives the mouse leaving), double-click to open (`/feeds/8`) checked in a headless browser; no
console errors.

**Step 8** `make check` green (frontend 223 tests). `/graph` checked on real data as above.

## Review
`/multi-review` on PR #49 (bugs, ponytail, spec, frontend). Verdict: ready after fixes. Red run for the new
tests: 3 route tests failed (no fade on nodes in the stub's colour, highlight kept after pointer leave, all
faded after the pinned feed dropped out) and `linkWidth(0, true)` was −Infinity.

Fixed:
- Arrowheads hidden under big dots (ponytail, frontend): the library sizes arrows and the hover area from
  `nodeVal`, which the build had dropped. Now `nodeRelSize={1}`, `nodeVal = radius²`; the custom
  `nodePointerAreaPaint` is gone.
- Highlight stuck after the mouse leaves the canvas (bugs): the library keeps hit-testing the last pointer
  position. `onPointerLeave` on the box clears the hover. Test added.
- A pinned or hovered feed dropped by a refetch faded everything (bugs, ponytail, frontend): an id not in
  the graph now counts as no highlight. Test added.
- `nodeColor` and the drawn fill disagreed (bugs): one `fillOf` (status + fade) feeds both, so the route test
  sees fading. Test added.
- `linkWidth(0)` was −Infinity (bugs): log of at least 1. Test extended.
- Pointer cursor over empty background (bugs): `showPointerCursor` only over feeds.
- Guard comments (spec): why the double-click is hand-rolled; that the force values were tuned on real data.
- Legend: "Not followed" → "Suggested" to match the tooltip and line label (ponytail, frontend); the legend's
  grey line swatch is solid grey (the 35% line was ~1.4:1 against the paper; the canvas lines stay faint).

Dropped: none.

### Lessons
- Taking over drawing from a canvas library (`replace` mode) means re-checking everything else that library
  derives from the props removed (here arrow placement and hit area from `nodeVal`). Read the library's draw
  code before dropping a sizing prop.
- The route-test stub reads props, so a prop the canvas ignores (`nodeColor` under `replace`) can pass tests
  while the drawing is wrong. Feed the stub and the drawing from one function.
- Force tuning took four screenshot rounds; a headless script that waits for the settle and scans for a
  tooltip (kept in the scratchpad) made hover/pin checkable without a human. Worth folding into `/qa`'s notes.

## Manual QA
### Walkthrough
1. [ ] With `make dev` + `make dev-fe` running, open `/graph` and wait for it to settle. Expected: no dots on top
   of each other; teal lines with arrows between followed feeds, drawn over the faint grey ones; suggested
   feeds gathered in clusters around the followed feeds that cite them.
2. [ ] Hover a followed feed. Expected: it, its neighbours and its links stay; everything else fades; the tooltip
   reads "<name> / followed · cited N · M sources".
3. [ ] Click that feed, then move the mouse away and over other feeds. Expected: the highlight stays on the clicked
   feed. Click the background: everything is back to normal.
4. [ ] Double-click a feed. Expected: its feed page opens.
5. [ ] Zoom in (scroll) past about 2.5x. Expected: suggested feeds get their names.

### /qa checks
/qa run 2026-12-29 at 34c1421 (isolated stack; canvas checks on the real 461-feed graph from the worktree's DB copy, served to the page by Playwright interception, since the fixture feeds have no links):
1. [x] The legend reads Followed, Suggested, Between followed feeds, To suggested feeds and "Size: times cited ·
   Hover a feed to see its links · click to pin · double-click to open"; its text has at least 4.5:1 contrast. (QA: all five texts found; text.secondary on the page background is about 5:1; 1-legend.png)
2. [x] Hovering a feed shows the tooltip "<name>" over "followed|suggested · cited N · M source(s)". (QA: "Lil'Log\nfollowed · cited 12 · 5 sources"; 2-hover.png)
3. [x] Hovering a feed changes the canvas (the rest fades); moving the mouse off the canvas restores it. (QA: canvas pixel signature changed on hover and matched the baseline after pointer left; 3-left.png)
4. [x] A click pins: the canvas stays highlighted after the mouse leaves, and the URL stays `/graph`. A background
   click restores the unhighlighted canvas. (QA: signature stayed changed after the mouse left, URL /graph; background click restored the baseline; 4a-pinned.png, 4b-unpinned.png)
5. [x] A double-click on a feed opens `/feeds/<id>`. (QA: opened /feeds/9)
6. [x] Arrowheads on followed→followed links show at the edge of the target dot, not hidden under it (zoomed
   screenshot). (QA: zoomed on Lil'Log, arrow tips meet the dot's edge; 6-arrows.png)
7. [x] Empty graph (empty DB): the "No feed links to show yet" message, no canvas. API down: the error Alert with
   Retry. (QA: fixture DB with no links shows the message, 0 canvases; API stopped: "Couldn't load the feed graph (502)" with Retry; 7a-empty.png, 7b-api-down.png)
8. [x] No console errors or warnings on `/graph` through checks 1-7. (QA: none from the app. Seen and excluded: 502s while the API was stopped, a 404 for /api/feeds/9 because the injected real graph's ids aren't in the QA DB, and Chrome's getImageData hint caused by the QA script's own pixel reads)
9. [ ] On the ~460-feed real graph, the settled layout has no stacked dots and visible clusters (judged on the
   screenshot). (needs you: whether the clusters read well is taste; no dots overlap in the screenshot, and Lil'Log, Metadata, Armin Ronacher and Simon Willison's weblog each have a cluster; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-4/screens/9-layout.png)

Explainer: ~/explainers/2026-12-29-T-045-graph-readability.html at 9eeb14a
