---
id: T-040
title: "Sitemap backfill for feeds that only carry recent posts"
milestone: —
status: in-progress
blocked_by: []
---

## Problem
Backfill only works for Blogger feeds (`POST /api/feeds/{id}/backfill`, else 409). A plain RSS/Atom feed only
carries its latest window, so older posts are never ingested: hamel's posts older than its 20-item window
(carried over from T-017), and lucumr's older posts (feed 3, `generic`). D-10 and `docs/architecture.md`
("`sitemap` ... comes later") already plan a sitemap backfill.

The gap also shows in the link graph. Found 2026-12-27 on `/articles/1885`: it links five older lucumr posts,
but only the one we have (doc 46) is in its Links list. The other four are own-site links to posts not in the
DB, so they're `skipped` with no fetch (T-031 open point 3), and links are extracted once per article. Adding
those posts later wouldn't re-match those rows.

## Goal
A feed whose site has a sitemap can load its whole archive, and links to the posts it adds show up in the
Links / Linked from lists.

## Scope (to settle at /plan-ticket)
- Find the site's sitemap (`/sitemap.xml`, or `Sitemap:` in `/robots.txt`; sitemap indexes followed).
- For each sitemap URL that isn't already a document of the feed: fetch the page once, extract with trafilatura
  (`ingestion/extract.py`, as for stubs and linked articles), keep it if it reads as an article, store a
  document keyed by URL. A later refresh entry for the same URL adopts it rather than duplicating (as candidate
  adoption already does for `source=link` documents).
- Run it the way Blogger backfill runs: resumable cursor in `feed.backfill_state`, continued by the poller each
  tick, at most one request at a time per host.
- After a backfill adds documents, re-match `skipped` own-site links whose URL now matches one (no fetch), so
  the citing articles list them.
- The 2022-11-01 cutoff for automatic LLM work (Q-13) still applies to backfilled posts.

### Open points (draft, with leans)
1. **Which sitemap URLs are posts.** Sitemaps also list tag, archive and about pages. (a) Fetch all and keep
   what extracts as an article (150+ words, like link resolution's `not_article`); (b) also require the URL to
   share a path shape with the feed's entry URLs (e.g. `/YYYY/MM/DD/slug/`). **Lean (b) then (a)**: fewer
   fetches, and the word check still drops what slips through. Measure on hamel and lucumr at planning.
2. **`published_at`.** (a) trafilatura's page date, else the sitemap's `lastmod`, else undated; (b) trafilatura
   only. **Lean (a)**, but check `lastmod` against real post dates first: many sites set it to the build date.
3. **Detection.** Run it for every `generic` feed whose site has a sitemap, or only on request. **Lean: the
   endpoint for any feed with a sitemap, the poller only for feeds you've started** (an archive can be hundreds
   of pages; check the size on the test feeds).
4. **Re-matching skipped links.** Re-match only own-site `skipped` rows, or every unresolved row by URL. **Lean:
   own-site only**; other `skipped` rows are skip-list hits that shouldn't change.

## Out of scope
- Crawling archive pages for sites without a sitemap.

## Findings (2026-12-28, measured on the followed feeds)
| Feed | Sitemap | URLs | Post-shaped (b) | Not in DB | `lastmod` |
|---|---|---|---|---|---|
| hamel (2) | robots → `/sitemap.xml` | 232 | 140 | 124 | all 2026-12-14: build date, useless |
| lucumr (3) | **none** (`/sitemap.xml`, `/robots.txt` 404) | — | — | — | — |
| simonwillison (4) | `/sitemap.xml` | 17,315 | 17,299 | 17,243 (5,544 dated 2022-11 on, by URL path) | none |
| raschka (5) | Substack | 87 | 84 | 61 | per post |
| huyenchip (6) | `/sitemap.xml` | 62 | ~55 once `//` paths are collapsed | ~50 | — |
| eugeneyan (7), lilianweng (9), mitchellh (10) | yes | 254 / 112 / 61 | 215 / 53 / 55 | **0**: the feed already carries everything | mixed |
| interconnects (8) | Substack | 398 | 395 | 374 | per post |
| registerspill (11) | Substack | 187 | 185 | 165 | per post |

- The path-shape filter (first path segment with digits as `0`, plus depth, taken from the feed's own entry URLs)
  drops tag, archive, about and home pages on every site, and keeps nothing a feed wouldn't carry.
- `lastmod` can't stand in for a publish date: hamel's is the site build time for every URL, Simon has none.
- Links per backfilled article: today's followed-feed articles average ~3 resolved (fetched) links each, so
  ~6,000 post-cutoff backfilled articles would queue ~18,000 link fetches and score ~6,000 articles.
- The motivating lucumr case (`/articles/1885`) has no sitemap, so this ticket alone doesn't fix it.

## Plan
Answer to "new feeds or only existing ones?": **both, by the same code.** Backfill is already a poller step
(`backfill_unfinished`, every 5-minute tick) for any active feed whose `backfill_state` isn't `done`; today it
picks only Blogger feeds. Widening it to generic feeds means a newly added feed, a followed candidate, and
every existing feed (their `backfill_state` is `{}`) all load their archive on the following ticks. No
separate "backfill existing feeds" path or script.

User-visible: older posts appear in All feeds, the feed's page and Library over the following ticks; those
dated from 2022-11-01 get scored (Suggestions) and their links extracted, like any feed article. Citing
articles' Links lists gain the backfilled targets. `POST /api/feeds/{id}/backfill` works for generic feeds.
No frontend change.

Technical choices made here (not open points):
- **Which URLs (scope point 1):** (b) then (a): keep sitemap URLs whose path shape matches one of the feed's
  entry URLs (paths normalized: `//` collapsed, `index.html` and trailing `/` dropped), then fetch and keep
  only pages that extract as an article (150+ words, the link-resolution threshold).
- **`published_at` (point 2):** (b) trafilatura's page date only, else undated (Findings: `lastmod` is often a
  build date). Undated backfilled posts aren't scored automatically (Q-13's existing rule).
- **Re-matching links (point 4):** when a backfill stores a document, every `document_link` row with that exact
  URL that isn't already `article` becomes `article` pointing at it. No "own-site only" filter needed: a
  skip-list hit can't share a URL with a stored post, and a row pointing at an article we now hold is right
  whatever its earlier status.
- **Pace:** at most 50 page fetches per feed per tick, one at a time (one feed = one host; feeds run in
  parallel as refreshes do). Keeps a tick short so refresh, links and scoring still run every 5 minutes. Simon's
  post-cutoff archive takes ~110 ticks (~9 h) in the background; the others finish in 1-8 ticks.
- **Cursor:** `backfill_state = {"pending": [urls...], "done": bool}`. The first call discovers and lists the
  sitemap; each call pops up to 50. A page that fails or isn't an article is dropped (one try, as for links).
  No sitemap → `{"done": true, "sitemap": null}`, so it's not retried each tick. A sitemap fetch failure leaves
  state empty and retries next tick. Same JSON column, no migration.
- **Source:** new `DocumentSource.SITEMAP` (`str_enum`, no migration): "how we found it". A later refresh entry
  with the same URL adopts the `sitemap` document as it already adopts `link` ones (no duplicate), and the
  sitemap pass skips URLs that are already any document.

### Steps
1. **Sitemap parsing** (`ingestion/sitemap.py`, pure). Tests: a `urlset` gives its `<loc>`s; a
   `sitemapindex` gives its child sitemaps; `Sitemap:` lines in robots.txt are found (case-insensitive), none →
   `/sitemap.xml`; non-XML or HTML → empty, no exception; the shape filter keeps `/2024/Jan/5/slug/` when the
   feed has `/2023/Dec/1/other/`, drops `/tag/x`, `/archive`, `/about`, `/`, and treats `//2023/...` and
   `.../index.html` like their clean forms.
2. **Sitemap backfill in `IngestionService`** (`services/ingestion.py`, `models/document.py`). Tests (fake
   client, temp DB): a generic feed's backfill stores the sitemap's post-shaped pages not already held, with
   source `sitemap`, the page's title and date; a tag page and a sub-150-word page aren't stored; a sitemap
   index is followed; the cursor stops at 50 fetches and the next call resumes; a page fetch failure drops
   that URL and continues; no sitemap → done and unsupported; a sitemap fetch failure → BackfillFailedError,
   state untouched; a URL already held (any source) isn't fetched; a later refresh entry with the same URL
   updates the sitemap document instead of adding one; `backfill_unfinished` runs active generic and Blogger
   feeds, not candidate or paused ones, and not ones marked done; a URL path-dated before 2022-11 isn't
   fetched; a fetched page dated before the cutoff (or undated) isn't stored.
3. **Re-match links** (`repos/link.py`, called from the backfill store). Tests: a `skipped` link whose URL a
   backfill then stores becomes `article` with that target, and shows in the citing article's Links; an
   `article` row pointing elsewhere is untouched.
4. **API** (`api/routers/feeds.py`): `POST /feeds/{id}/backfill` on a generic feed with a sitemap returns the
   counts; one with no sitemap → 409 "Feed has no sitemap or Blogger archive". `make gen-api` if the schema
   text changes.
5. **Docs**: `docs/architecture.md` (backfill section, the `sitemap` source value), D-10 marked done, decision
   log row, README if it lists backfill.

### Open points
1. **Automatic for every feed (your question).** (a) The poller backfills every active feed with a sitemap,
   new and existing alike; (b) the poller only continues backfills you start via the endpoint (the draft
   lean); (c) automatic for feeds added from now on, existing ones only on request.
   **Recommend: (a).** It's what you asked for, it's the same path Blogger feeds already take, and (c) would
   need a "was added after T-040" flag for no gain. Cost depends on point 2.
   *Settled 2026-12-28: (a).* `backfill_unfinished` runs every active feed (generic or Blogger) whose
   `backfill_state` isn't done; candidates and paused feeds only via the endpoint.
2. **How far back, given Simon's 17k-post archive.** (a) Whole archive for every feed; Q-13's cutoff still
   limits scoring and link extraction to posts from 2022-11-01 (~6,000 backfilled posts get scored, ~18,000
   link fetches, many new candidate feeds in Suggestions); (b) whole archive, but backfilled posts get no
   automatic link extraction (scored only; their links stay unrecorded until some later ticket); (c) only back
   to the cutoff: skip URLs whose path dates them before 2022-11-01 and drop fetched pages dated earlier
   (Simon ~5.5k, everything else mostly whole).
   **Recommend: (a).** It's the ticket's goal (whole archive, links show up), the cutoff already caps LLM work,
   and link fetches run in the background at the existing pace. Pick (b) if a flood of Simon-sourced
   candidate feeds in Suggestions sounds unwelcome; (c) if you don't want pre-2022 posts stored at all.
   *Settled 2026-12-28: (c).* Older posts (e.g. most of Simon's archive) are noise for now; the point is
   LLM-era posts. Design: sitemap backfill stores only posts from 2022-11-01 (`scoring.CUTOFF`, one constant).
   A URL whose path dates it (`/YYYY/`, `/YYYY/MM/`, `/YYYY/Mon/`) before the cutoff month is dropped without
   a fetch; a fetched page dated before the cutoff is dropped. Blogger backfill is unchanged (whole archive,
   already done for murat). Simon: ~5,500 fetches (~110 ticks, ~9 h).
3. **lucumr has no sitemap.** The ticket's motivating example isn't fixed here. (a) File a follow-up ticket
   for archive-page crawling (lucumr has `/archive/` and per-year pages) and keep this ticket sitemap-only;
   (b) add an archive-page fallback in this ticket.
   **Recommend: (a).** Crawling archive pages is a different parser per site and is already out of scope here.
   *Settled 2026-12-28: (a).* Filed as [T-041](T-041-archive-page-backfill.md).
4. **Undated pages (follows from 2).** A fetched page with no date trafilatura can read can't be placed
   against the cutoff. (a) Drop it; (b) store it (undated, so never scored automatically per Q-13).
   **Recommend: (a).** It matches "only LLM-era posts": an undated backfilled post would sit unscored in All
   feeds and Library with no way to tell its age. Feed entries without dates are unaffected (they come from
   the feed, not this path).
   *Settled 2026-12-28: (a).* Undated fetched pages are dropped.

*Go-ahead 2026-12-28*

## Build log
**Step 1** (sitemap parsing, `ingestion/sitemap.py`). Red: `tests/ingestion/test_sitemap.py` failed at
collection (module missing). Green: 8 tests. Deviations: the shape includes the host (another host's URLs in a
sitemap never match), gzipped sitemaps are read (one `gzip.decompress`), and `page_key` (host + cleaned path)
is the "already held" comparison, since huyenchip's feed URLs have `//` where its sitemap has `/`. A month
segment counts only as an exact name or abbreviation (`/2022/maybe-later/` isn't May).
**Step 2** (sitemap backfill in `IngestionService`). Red: 11 tests in `tests/services/test_sitemap_backfill.py`
failed (generic feeds raised BackfillUnsupportedError; no `SITEMAP_BATCH`). Green: 11, plus 362 overall.
Deviations: `backfill_state` for a site with no sitemap is `{"done": true, "no_sitemap": true}` (not
`"sitemap": null`). A sitemap 404/410 counts as "none"; any other failure is BackfillFailedError and retried
next tick. A feed with no documents yet isn't listed (no URL shapes to match) until its first refresh. Page
fetches run outside the per-feed lock; storing re-reads the cursor under it, so a parallel endpoint call and
poller tick can't store a batch twice. `FeedFetchError` carries the HTTP status. `MIN_WORDS` moved to
`ingestion/extract.py` as `ARTICLE_MIN_WORDS`, shared by links and backfill. `DocumentRepo.find_by_url` takes
`sources=` (a refresh adopts `link` and `sitemap` documents). Three old tests changed: the polling test marks its
feed done (it counts fetches), and "generic feeds are refused" moved to the sitemap tests (refused only with no
sitemap).
**Step 3** (re-match links). Red: the repo test failed (`DocumentLinkRepo` had no `link_to`) and the service
test found no Links target. Green: 364 overall. `link_to` takes both the sitemap URL and the page's final URL
(normalized, as link rows are). Backfill flushes once after the batch's pages are fetched, to get ids for it.
**Step 4** (API). Red: the 409 test failed on the old "Feed has no backfill" message. Green: 365 backend, and
`make check` passes. The generic-feed backfill test returned counts as soon as step 2 landed; the step only
changed the 409/502 text, and `make gen-api` regenerated `schema.d.ts` for the new descriptions.
**Step 5** (docs). `docs/architecture.md`: adapters, backfill (the sitemap path), the `backfill_state` and
`source` rows, following a candidate adopting `sitemap` documents. D-10 marked resolved. README has no backfill
text. Decision-log row was added at the plan gate.

## Review
`/multi-review` on PR #38 (bugs, ponytail, spec; no frontend reviewer, only the generated `schema.d.ts`
changed). Each fix below got a failing test first (7 red, then 370 green).

Fixed:
1. A robots.txt timeout or 5xx fell back to `/sitemap.xml`, and a 404 there marked the feed `no_sitemap` for
   good. When every robots-listed sitemap 404'd, `/sitemap.xml` was never tried. Now a robots.txt or sitemap
   failure other than 404/410 is BackfillFailedError (retried next tick), and `/sitemap.xml` is the last try.
   _[bugs, ponytail]_
2. "Already held" checked only this feed's documents; the plan said any document. Listing and storing now
   compare against every document on the site's host (`DocumentRepo.urls_on_host`). _[ponytail, spec]_
3. A post whose URL a feed entry already uses as its dedupe key (FeedBurner: guid = post URL, link = redirect)
   raised IntegrityError and rolled back the batch every tick. It's now skipped. _[bugs, ponytail]_
4. Blogs with one-segment post URLs (`/my-post/`, Ghost's default) matched no shape. One-segment paths now share
   one shape. _[bugs]_
5. `www.` vs bare host never matched. `host()` drops `www.`. _[bugs]_
6. A `shortcut:` comment on retry-every-tick for a site that always fails; a warning when `MAX_SITEMAPS` cuts
   the crawl short; the endpoint docstring covers sitemap feeds; a guard comment on `link_to` rewriting every
   non-article row. _[bugs, ponytail, spec]_

7. QA check 3 (2026-12-28): an Interconnects sitemap URL redirected to `blog.trilliumlabs.org`, already held by
   another feed, and was stored again. A page whose final URL is on another host is now dropped (a cross-post
   isn't the feed's post). Red: the new test stored 1; green: 371.

Dropped:
- `no_sitemap` stays permanent once set. After fix 1, only a real 404/410 or a response that isn't a sitemap
  sets it; a site adding a sitemap later is rare and fixed by clearing `backfill_state`. _[bugs]_
- No size limit on `gzip.decompress`. Single user, sites they follow, and httpx already reads the whole body.
  _[bugs]_

Real-network re-run on a copy of main's DB (one call per feed): hamel 16 new (its undated "notes" wiki pages
drop by design), raschka 49, huyenchip 3, interconnects 50, lilianweng 2 (one-segment URLs, fix 4),
registerspill 50; eugeneyan and mitchellh 0 (feed already complete); lucumr no sitemap (T-041).

### Lessons
- Real sitemaps were measured at planning time, but only the happy paths. The robots.txt and `www.` cases came
  out of review; a one-line "what if this fetch fails / spells the host differently" pass over each new
  network call would have caught them before the PR.
- "Any document" in the plan was written then narrowed silently in the code. When the plan names a scope
  ("any source"), the test should use that scope (another feed's document), not the easy one.

## Manual QA
Run from this worktree (`make dev` + `make dev-fe` print their URLs). The worktree's `data/app.db` is a copy of
main's, so the poller backfills your real feeds over the network, and with `BLOG_AGG_OPENAI_API_KEY` set it
scores the post-cutoff articles it adds (a few hundred in the first hour; Simon Willison's ~5,500 over ~9 h).
`/qa` runs on a copy of this DB.

### Walkthrough
1. [ ] `make dev`, and watch its log for a few minutes. Expected: lines like `feed 8 sitemap backfill: 50 new,
   324 left` within the first tick, and `feed 3: no sitemap, no backfill` for lucumr; refreshes still log as usual.
2. [ ] Open the Interconnects feed page (`/feeds/8`). Expected: posts from 2023-2025 under the recent ones, newest
   first; nothing dated before November 2022.
3. [ ] Open one of those older posts. Expected: its title, date and full body, like a feed article.
4. [ ] After the next tick or two, open Suggestions. Expected: some backfilled posts appear, scored, among the
   others.
5. [ ] Open the hamel feed page (`/feeds/2`). Expected: older blog posts appear, not his undated "notes" pages.

### /qa checks
/qa run 2026-12-28 at e79c72e (re-run after the QA check 3 fix; QA stack on a fresh copy of the worktree DB, real network; check 6 on a second copy, one poller tick):
1. [x] `curl -X POST /api/feeds/2/backfill` (hamel) on the DB copy: 200 with `new` > 0; repeat until `new` is 0
   and `backfill_state.done` is true (`sqlite3`); a further call is 200 `{"new": 0}` and fetches nothing. (QA: 200 `new` 16, 20, 8, then 0; `done` true after the third; the next call 200 in 0.001 s, no fetch)
2. [x] `curl -X POST /api/feeds/3/backfill` (lucumr): 409 `{"detail": "Feed has no sitemap or Blogger archive"}`;
   `POST /api/feeds/9999/backfill`: 404. (QA: 409 `{"detail":"Feed has no sitemap or Blogger archive"}`; 9999 → 404 `{"detail":"Feed not found"}`)
3. [x] After backfilling feeds 2, 5, 6, 8, 11 (a few calls each): every `source='sitemap'` document has a
   `published_at` on or after 2022-11-01 (none null), and no two documents share a URL ignoring scheme, `www.`
   and a trailing `/`. (QA: 547 `sitemap` documents (hamel 44, raschka 58, huyenchip 3, interconnects 276, lilianweng 2, registerspill 164), earliest 2022-11-04, 0 null, 0 before the cutoff; 0 duplicate URLs ignoring scheme, `www.` and trailing `/`, across the whole DB; the trilliumlabs cross-post isn't stored)
4. [x] A backfilled article in the browser (`/articles/<id>` of a `sitemap` document): title, date and body
   render, no console errors (relative links and images pointing at the app are T-039, not this ticket). (QA: `/articles/2281` "Join my new subscriber chat", "Interconnects AI · Nathan Lambert · Nov 10, 2022", full body; console empty; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-6/screens/4-article.png)
5. [x] Re-matched links: `document_link` rows whose `target_document_id` is a `sitemap` document exist after the
   backfills (count them); one citing article's Links list in the UI shows the backfilled post. (QA: 105 link rows → 69 `sitemap` documents; `/articles/29` Links list shows "P2: Modern IR Evals For RAG · Hamel's Blog · Jul 2, 2025" (doc 1939, backfilled); /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-6/screens/5-links.png)
6. [x] Poller on (`BLOG_AGG_POLL_FEEDS=true`, a fresh DB copy): after the first tick, the log shows sitemap
   backfill lines for the feeds with sitemaps, `backfill_state.pending` shrinks by at most 50 per feed per tick,
   and the tick's refresh, link and scoring steps still run. (QA: one tick on a fresh copy: `sitemap backfill` lines for feeds 2 (16 new, 70 left), 4 (50, 5434 left), 5 (49, 10 left), 6, 7, 8 (49, 324 left), 9, 10, 11 (50, 114 left); `feed 3: no sitemap, no backfill`; no batch above 50; link resolution ran after (92 log lines); tick 162 s. Scoring not run: no decision client, to spend nothing)
7. [x] `/feeds` and the feed list in the UI: backfilled posts show under their feed in All feeds and the feed's
   page counts; no layout change. (QA: `/feeds/8` newest first, layout unchanged; API `feed_id=8` reaches back to 2024-06-18 by item 200 (backfilled posts); no console errors; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-6/screens/7-feed.png, /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-6/screens/7b-allfeeds.png)

Earlier run:
/qa run 2026-12-28 at 9aa20ca (QA stack on a copy of the worktree DB, real network; check 6 on a second copy, one poller tick with no decision client):
1. [x] `curl -X POST /api/feeds/2/backfill` (hamel) on the DB copy: 200 with `new` > 0; repeat until `new` is 0
   and `backfill_state.done` is true (`sqlite3`); a further call is 200 `{"new": 0}` and fetches nothing. (QA: 200 `new` 16, 20, 8, then 0 three times; `backfill_state` `{"pending": [], "done": true}` after the third; the done call took 0.03 s, no fetch)
2. [x] `curl -X POST /api/feeds/3/backfill` (lucumr): 409 `{"detail": "Feed has no sitemap or Blogger archive"}`;
   `POST /api/feeds/9999/backfill`: 404. (QA: `409 {"detail":"Feed has no sitemap or Blogger archive"}`; 9999 → `404 {"detail":"Feed not found"}`)
3. [ ] After backfilling feeds 2, 5, 6, 8, 11 (a few calls each): every `source='sitemap'` document has a
   `published_at` on or after 2022-11-01 (none null), and no two documents share a URL ignoring scheme, `www.`
   and a trailing `/`. (QA FAIL: dates pass: 548 `sitemap` documents, earliest 2022-11-04, 0 null, 0 before the cutoff; per feed hamel 44, raschka 58, huyenchip 3, interconnects 277, lilianweng 2, registerspill 164. But one duplicate: interconnects' sitemap URL redirected to `blog.trilliumlabs.org/p/introducing-trillium-labs`, which feed 56 already holds as a `link` document, and backfill stored it again as `8:sitemap`. The held check only covers the feed's own host, and nothing rejects a page whose final URL is on another host.)
4. [x] A backfilled article in the browser (`/articles/<id>` of a `sitemap` document): title, date and body
   render, no console errors (relative links and images pointing at the app are T-039, not this ticket). (QA: `/articles/2282` "Join my new subscriber chat", "Interconnects AI · Nathan Lambert · Nov 10, 2022", full body; console empty; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-6/screens/4-article.png)
5. [x] Re-matched links: `document_link` rows whose `target_document_id` is a `sitemap` document exist after the
   backfills (count them); one citing article's Links list in the UI shows the backfilled post. (QA: 105 link rows → 69 `sitemap` documents; `/articles/29` (AI Evals) Links list shows "P2: Modern IR Evals For RAG · Hamel's Blog · Jul 2, 2025", a backfilled post; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-6/screens/5-links.png)
6. [x] Poller on (`BLOG_AGG_POLL_FEEDS=true`, a fresh DB copy): after the first tick, the log shows sitemap
   backfill lines for the feeds with sitemaps, `backfill_state.pending` shrinks by at most 50 per feed per tick,
   and the tick's refresh, link and scoring steps still run. (QA: one tick: `sitemap backfill` lines for feeds 2 (16 new, 70 left), 4 (50, 5434 left), 5, 6, 7, 8 (50, 324 left), 9, 10, 11 (50, 114 left), `feed 3: no sitemap, no backfill`; no batch above 50; link resolution then ran (94 link log lines); tick 181 s. Scoring not run: no decision client, to spend nothing)
7. [x] `/feeds` and the feed list in the UI: backfilled posts show under their feed in All feeds and the feed's
   page counts; no layout change. (QA: `/feeds/8` lists newest first, same layout; API `feed_id=8` reaches back to 2024-06-18 by item 200 (backfilled posts); no console errors; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-6/screens/7-feed.png, /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-6/screens/7b-allfeeds.png)

Explainer: ~/explainers/2026-12-28-T-040-sitemap-backfill.html at 640feb3
