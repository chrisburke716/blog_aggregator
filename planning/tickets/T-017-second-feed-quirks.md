---
id: T-017
title: "Second feed: hamel stubs extraction + Blogger backfill"
milestone: M3
status: done
blocked_by: [T-009]
---

## Scope
- Full-text extraction (trafilatura) for `stub` documents whose URL is a real article (architecture.md
  "Ingestion flow"); `extracted` or `failed`.
- Blogger pagination backfill (`?start-index=N&max-results=150`, cursor in `feed.backfill_state`).
- Ingest hamel.dev end to end with its site-URL stubs (T-003 findings).

## Carried over
- From T-009: stubs are stored with `content_status=stub` and the summary as excerpt; nothing extracts them yet.
- From T-009 review: RSS feeds that put the whole post in `<description>` (feedparser `summary`) are stored as
  `stub` because only `content`/`content:encoded` counts as full. Decide how to tell a full description from a
  teaser before ingesting a second RSS feed.
- From T-009 review: the dedupe fallback relies on the feed's site URL. With no channel `<link>`, link-out stubs
  that share one guid/link would collapse into one document.
- From T-012: `POST /api/feeds` creates feeds with `adapter=generic`; detect the adapter (Blogger URL pattern)
  when a feed is added, in `FeedService.add`.
- From T-009: the service always uses the generic adapter (`# shortcut:` in `services/ingestion.py`); dispatch
  on `feed.adapter` when the blogger adapter lands.
- From T-011: murat (Blogger) posts write math as LaTeX that the site renders with MathJax; the article page
  shows raw `$...$`. Runs of `<br>` in Blogger HTML leave large gaps on the article page. Decide whether to
  render math (e.g. KaTeX) and collapse `<br>` runs at ingestion or display.

Carried-over items: description vs teaser → step 1; adapter detection and dispatch → step 4 (from `<generator>` at
refresh, not the URL at add); dedupe without a channel `<link>` → T-018; math and `<br>` runs → T-020.

## Plan

### What changed since T-003 (live feeds, 2026-12-18)
- **hamel.dev no longer uses `content:encoded`.** 13/20 items put the whole post in `<description>` (405 to 18k
  words of text) with a real article URL. 7/20 are link-out stubs whose `link` and `guid` are `https://hamel.dev/`
  (4 to 20 words). Today every hamel item would be stored as `stub`, so the T-009 carried-over question ("full
  description vs teaser") is the main fix here, not extraction.
- hamel's site-URL stubs can't be extracted: the feed has no article URL for them. They stay `stub` (architecture.md
  already says so).
- murat's feed declares `<generator>Blogger</generator>`, so the Blogger adapter can be detected from the feed
  itself, custom domains included.

### Steps
1. **A long description counts as full content.** `ingestion/content.py`: with no `content_html`, a summary whose
   text is at least `FULL_DESCRIPTION_WORDS = 150` words is stored as `full` (html, text, word count from the
   summary; raw HTML is the summary as received). Fixture: a trimmed copy of the live hamel feed shape
   (`hamel_description_rss.xml`: 2 full-description items, 2 site-URL stubs, 1 short teaser with a real URL).
   Tests:
   - an RSS item with a 150+ word description and no `content:encoded` is stored `full`, with its text and word count
   - a one-line description is still `stub` with the description as excerpt
   - `content:encoded` still wins over a long description
   - ingesting the hamel-shaped fixture gives 2 full, 3 stubs, 5 documents (site-URL stubs don't collapse)
2. **Stored stubs are reprocessed on refresh**, so a feed ingested before this change (or before extraction)
   upgrades. `services/ingestion.py`: an existing `stub` document is refilled when processing would now give it
   content (full, or an extraction attempt for a real URL); site-URL stubs are left alone and not counted as updated.
   Tests:
   - a document stored as `stub` becomes `full` on the next refresh of a feed that now has the long description
   - refreshing a feed with site-URL stubs twice reports 0 updated the second time
3. **Extraction for stubs with a real article URL.** Add `trafilatura` (D-04). `ingestion/extract.py`: pure
   `extract(page: bytes, url) -> ProcessedContent | None` (trafilatura to HTML with formatting, links, images;
   then the same nh3 sanitize + text as feed content; status `extracted`, raw HTML = trafilatura's HTML, not the
   whole page). The service fetches the page with the existing `FeedClient.fetch` (a plain GET) for a new or
   reprocessed stub whose URL isn't the site URL; fetch error or nothing extracted → `failed`, excerpt kept, and the
   refresh still succeeds. `extracted`/`failed` documents aren't fetched again (no retry; `# shortcut:`).
   Tests:
   - a teaser item whose article page is a fixture HTML file is stored `extracted` with the article's text, not the page chrome
   - an article page that 404s leaves the document `failed` with its excerpt, and the refresh reports `ok`
   - a site-URL stub is never fetched (the fake client sees no request for it)
   - an `extracted` document isn't fetched again on the next refresh
   - `extract` returns None for a page with no article (empty body)
4. **Blogger adapter, detected from the feed.** `ingestion/adapters/blogger.py`: `page_url(feed_url, start, size)`
   (adds `start-index`/`max-results`, keeps other query params); parsing stays the generic one. `FeedData` gains
   `generator`; a refresh sets `feed.adapter = "blogger"` when the feed says Blogger. This replaces the
   `# shortcut:` in `services/ingestion.py` and covers both newly added feeds (add runs a refresh) and the already
   seeded murat feed, with no data migration.
   Tests:
   - refreshing the murat fixture sets the feed's adapter to `blogger`; the hamel fixture leaves `generic`
   - `page_url` builds `?start-index=151&max-results=150` and keeps an existing `alt=rss`
5. **Backfill: `POST /api/feeds/{id}/backfill`.** `IngestionService.backfill(feed)` fetches pages of 150 from
   `backfill_state["next_start"]` (default 1) to the end, upserts entries like a refresh (same dedupe, so overlap
   with the latest entries is harmless), and commits after each page with the new cursor. A page with fewer than
   150 entries ends it (`backfill_state["done"] = true`). It takes the refresh lock, and runs synchronously in the
   request (murat: 6 pages). Router → `FeedService.backfill` → ingestion; response `{feed_id, new, updated, done}`.
   Errors: 404 unknown feed, 409 removed, 409 feed has no backfill (not Blogger), 502 when a page fetch/parse fails
   (cursor kept, so a re-run resumes). `make gen-api`.
   Tests (one per layer, like `/api/health`):
   - backfilling a Blogger feed over 3 fixture pages (150, 150, 20 entries) stores 320 documents and marks it done
   - a failure on page 2 keeps page 1's documents and the cursor at 151; the next backfill resumes there
   - backfilling a done feed fetches nothing; a generic feed gets 409; a removed feed 409; unknown 404
   - the endpoint returns the counts and `done`, and 502 with the error when the fetch fails
6. **Docs.** architecture.md "Ingestion flow" (description-as-full rule, extraction, adapter detection from the
   feed, backfill endpoint), decision log rows, D-04 marked resolved for trafilatura.
7. **Real feeds.** Against a temp DB: add `https://hamel.dev/` and check full vs stub counts; backfill murat and
   check the count against the feed's `totalResults`. Log the numbers here.

**User-visible:** hamel posts open in full on the article page; murat's archive goes back to its first post after
one backfill call (no UI for it yet, see open point 3). Not visible: adapter detection, reprocessing.

**Resolves:** D-04 (trafilatura for extraction). Carried-over items: description vs teaser (step 1), adapter
detection and dispatch (step 4); the rest per open points 4-5.

### Open points
1. **When is a description "full content"?** It changes T-009's rule (only `content`/`content:encoded` is full).
   - (a) text of 150+ words → `full` (hamel: stubs are ≤20 words, posts ≥405)
   - (b) never trust descriptions; extract every real-URL stub from the web page (13 page fetches for hamel on
     first add, and trafilatura's HTML is plainer than the feed's: code blocks and figures can suffer)
   - (c) any description with block HTML (`<p>`, `<pre>`) → full (fragile: some teasers are one `<p>`)
   **Recommend (a):** clean split on both real feeds, uses the author's own HTML, no extra fetches. A teaser
   longer than 150 words would show as full but cut off; extraction catches the rest.
   *Settled 2026-12-18: (a), 150+ words of description text is `full`.*
2. **Build extraction now?** After point 1, neither murat nor hamel has an extractable stub, so step 3 serves feeds
   we don't follow yet.
   - (a) build it now (ticket scope; T-018's OPML import will bring teaser feeds)
   - (b) drop step 3, carry extraction to T-018
   **Recommend (a):** it's small and the ticket asks for it; the fixture tests keep it honest without a live user.
   Cost: a refresh that finds new teasers fetches their pages inside the request (30s timeout each), until T-019.
   *Settled 2026-12-18: (a), build extraction now.*
3. **How is backfill triggered?** Architecture says it's a separate operation, never inside a refresh.
   - (a) `POST /api/feeds/{id}/backfill` only, run by hand (curl or `/docs`); T-019's scheduler later runs
     unfinished backfills on its own
   - (b) start it automatically after adding a Blogger feed, in a background thread
   - (c) one page per normal refresh (breaks the architecture rule)
   - (d) (a) plus a "Load older posts" button on the feed page (frontend work)
   **Recommend (a):** smallest; murat needs it once; automatic runs belong with T-019's scheduler (carried there).
   *Settled 2026-12-18: (a), endpoint only; automatic backfill carried to T-019.*
4. **Adapter detection from `<generator>` instead of the URL pattern** (architecture.md says "by detecting the URL
   pattern", T-012 carried "in `FeedService.add`"). Detecting at refresh covers custom-domain Blogger blogs and the
   already-seeded murat feed without a migration. **Recommend:** detect from the feed, update architecture.md.
   *Settled 2026-12-18: detect from `<generator>` at refresh; architecture.md updated in step 6.*
5. **Out of scope, where to carry:**
   - murat math (LaTeX) and `<br>` runs on the article page (from T-011): display work, not ingestion → new ticket
     T-020 "Article rendering: math and `<br>` runs" (M3)
   - dedupe of link-out stubs when a feed has no channel `<link>` (from T-009): no current feed hits it → T-018
     (OPML brings unknown feeds)
   - hamel posts older than its 20-item window (sitemap backfill, architecture.md "comes later") → a later ticket,
     not now
   **Recommend:** as listed.
   *Settled 2026-12-18: as listed. T-020 created; T-018 and T-019 carry their items.*

6. **Site-URL stubs link only to the homepage** (raised in the walkthrough, 2026-12-18). hamel's 7 talk and notes
   items ("Stop Saying RAG Is Dead", "Thoughts On A Month With Devin", …) have `link` and `guid` = `https://hamel.dev/`,
   so "Open original" goes to the homepage. The homepage listing does link each one, e.g.
   `<a href="./notes/llm/rag/not_dead.html" class="title listing-title">Stop Saying RAG Is Dead</a>`, and one points
   off-site (Devin → answer.ai). The plan kept these as `stub` ("no article URL"), and so did architecture.md.
   - (a) in T-017: when a refresh has site-URL stubs, fetch the site URL once and match each stub's title to a link
     whose text is exactly that title (generic, not Quarto-specific). A match sets the document's `url`, and the stub
     then goes through the normal extraction (`extracted`/`failed`). No match leaves it a site-URL stub as today. The
     dedupe key stays the one computed from the feed (the title+date hash), so nothing duplicates. Cost: one homepage
     fetch per refresh that has such stubs, plus one fetch per newly resolved article. Existing rows upgrade through
     the stub reprocessing that is already in place.
   - (b) carry it to a new ticket and merge T-017 as is: the summary shows, and the link goes to the homepage.
   - (c) like (a), but match Quarto's `listing-title` class only: more precise, but only for Quarto blogs.
   **Recommend (a):** it's the T-003 idea ("find it from the site listing page"), small, and reuses extraction.
   Matching the exact title text keeps false links unlikely, and a miss changes nothing.
   *Settled 2026-12-18: (a). Built as step 8 below.*

8. **Site-URL stubs find their article on the site's listing page.** `ingestion/discovery.py`: pure
   `title_links(page, base_url) -> dict[str, str]` (anchor text, whitespace-collapsed → absolute href, first wins).
   `services/ingestion.py`: while storing, a stub entry whose URL is the site URL gets its URL from the site page
   (fetched at most once per refresh or backfill page, only when such a stub needs processing), then goes through
   extraction. The dedupe key is computed from the feed entry before that, so it doesn't change.
   Tests:
   - `title_links` maps exact anchor text to absolute URLs, and the first of two equal titles wins
   - a site-URL stub whose title is linked on the homepage gets that URL and is `extracted`
   - a site-URL stub missing from the homepage stays a `stub` with the site URL; a failing homepage fetch does too,
     and the refresh is `ok`
   - a refresh with no site-URL stubs doesn't fetch the homepage
   - a stored site-URL stub is upgraded on the next refresh, with no duplicate document

*Go-ahead 2026-12-18*

## Build log
**Step 1** Red: `test_long_description_without_content_is_full` and
`test_feed_with_whole_posts_in_descriptions_stores_them_full` failed with `stub` where `full` was expected. The
under-threshold and `content:encoded`-wins tests passed first as guards. `content.process` now takes a 150+ word
description as the content; the HTML-to-content part is split out as `from_html` for extraction (step 3). The
new fixture joins `make seed-fixtures`, so the seed test now expects three feeds.
**Step 2** Red: `test_stub_stored_before_now_becomes_full_on_the_next_refresh` failed with `updated == 0` (the
stub was left alone). The site-URL "not reprocessed" test passed first as a guard. A refresh now also rewrites an
existing `stub` when processing the entry gives content.
**Step 3** trafilatura 2.4.0 installs and runs on Python 3.14. Red (with an `extract` placeholder returning None,
so the failures were the missing behavior, not an import error): the article test got None; the teaser stayed
`stub` instead of `extracted`/`failed`; the fetch log showed no article request. The empty-page test passed first
as a guard. Deviations: the feed's own excerpt is kept over the extracted one (it's the author's summary).
`make seed-fixtures` now answers 404 for article pages rather than raising, so the fixture teaser seeds as
`failed`. trafilatura's import-time urllib3 SOCKS warning is filtered in pytest config.
**Step 4** Red: `page_url` returned the feed URL unchanged; `test_refresh_detects_blogger_feeds_from_the_generator`
got `("generic", "generic")`. `FeedData` now carries `generator`; a refresh sets `adapter = "blogger"` when it is
`Blogger`. Parsing stays generic for both, so the dispatch `# shortcut:` is gone rather than replaced. Checked live:
murat's feed returns 150 entries for `max-results=500`, so 150 is Blogger's real cap.
**Step 5** Red: the service tests failed with `IngestionService` having no `backfill_by_id`, the API tests with 404
(no route). Deviations from the plan: (1) the router calls `IngestionService.backfill_by_id` directly, like
`/feeds/{id}/refresh`, instead of going through `FeedService`; (2) a page failure surfaces as the service's
`BackfillFailedError`, so the router doesn't import `clients/`; (3) backfill moves the cursor by the number of
entries received and stops on an empty page rather than on a short page, so a blog that pages smaller than 150
isn't cut off (one extra request at the end). The synthetic Blogger archive is a `blogger_archive` fixture in
`conftest.py`. Added a guard: a backfill overlapping the entries a refresh already stored adds no duplicates.
**Step 6** architecture.md: ingestion flow and its bullets (content rule, extraction, adapter detection, backfill
endpoint), module map, and the `adapter`/`backfill_state` columns. Decision log rows and D-04/D-10 were updated at
the plan gate. No new settings, so `.env.example` is unchanged.
**Step 7** Live, temp DB, 2026-12-18. Adding `https://hamel.dev/` found `/index.xml`, adapter `generic`: 13 `full`,
7 `stub` (the site-URL items), 0.6s. Adding `https://muratbuffalo.blogspot.com/` found `/feeds/posts/default`,
adapter `blogger`, 25 `full`. Backfill: 828 new, 853 in total (= the feed's `totalResults`), cursor 854, done,
3.6s for 7 requests. A second backfill fetched nothing. Extraction on real pages: hamel's field guide (6159 words)
and a murat post (1669 words), text starting at the article, not the nav. trafilatura's urllib3 SOCKS warning
prints once at process start (harmless; filtered only in pytest).
**Step 8** (added after walkthrough step 2, open point 6) Red: `title_links` returned `{}` (placeholder), and the three
service tests that need a homepage match failed: the RAG stub kept `https://hamel.example.com/`, and the fetch log
had no homepage request. The miss/failed-homepage and no-site-stub guards passed first. One extra test was found
while building: an Atom entry whose `updated` date changes would have rewritten a resolved document back to the site
URL. It failed first (url back to the homepage, `stub`); the lookup now also runs for edited entries. Live, on a copy
of `data/app.db` with the headers cleared: hamel's 7 site-URL stubs all got their real URLs (3 off-site: 2 answer.ai,
1 parlance-labs). 6 `extracted` (458 to 3772 words), 1 `failed`: the parlance-labs URL is a Quarto JavaScript
redirect page with no article. The link is still right, and a browser follows the redirect. 1.2s. A refresh after that
fetched no homepage.

## Review
`/multi-review` on PR #14: three reviewers (bugs, ponytail, spec). Frontend skipped because the only `frontend/`
change is the generated `schema.d.ts`.

**Fixed**
- Feeds stored before this change answer 304, which returns before Blogger detection and stub reprocessing.
  `data/app.db` had a cached ETag or Last-Modified header on all 4 feeds, all still `generic`. Raised by all three
  reviewers. The new data migration `53a0348f1ae1` clears `etag`/`last_modified` so the next refresh fetches each
  feed in full. Test: the migration nulls the headers (red first: the headers were still there).
- Backfill stopped only on an empty page, so a server ignoring `start-index` would loop forever while holding the
  refresh lock. It now stops on a page that adds no new documents. Test: a server returning the same page for any
  start-index (red first: it hung until killed by `timeout`).
- `BackfillResult.done` / `BackfillResponse.done` were always true. Dropped, and `make gen-api` re-run.
- An exception from `extract` would fail every refresh of that feed. Probing with random bytes, a fake PDF and
  broken HTML never made it raise, but it's a third-party parser on arbitrary pages. It is now caught and logged,
  and the document is marked `failed`. Test with a raising `extract`: fails without the guard, passes with it.
- Added a guard comment that `adapter` is never set back to `generic`.

**Dropped**
- Add `orderby=published` to page URLs: checked live, Blogger's default order is already newest-published first.
- Article fetches inside the refresh lock: already a `shortcut:` and carried to T-019.
- A 150+ word teaser stored as full: settled at the plan gate.
- The site-URL check missing `www`/scheme variants; the backfill cursor counting filtered entries; a failed
  extraction counting as "updated"; `failed` never retried. All low confidence or by design, and no current feed
  hits them.

**Step 8 review** (one bugs reviewer on `55d2e9c`). Fixed, each with a test that failed first:
- An edited, already-resolved entry whose homepage then fails, or no longer lists it, would revert to the site URL
  and lose its article. It now reuses the stored URL.
- `title_links` accepted `mailto:`/`javascript:` links. It now keeps only http(s).
- Added a `shortcut:` comment: the homepage is refetched on each refresh while some stub stays unmatched.

Dropped: "the resolved URL may already be another entry of the same feed". Normal entries are keyed by their raw guid,
so a lookup by URL wouldn't catch them reliably, and no feed we follow lists an article both ways.

## Lessons
- The live check (step 7) used a fresh DB, so it couldn't see what happens to existing data. For an ingestion
  change, also refresh against a copy of `data/app.db`. The plan claimed "no data migration" without checking the
  304 path.
- Loops that page through a remote API need a stop condition that doesn't trust the server. Worth a line in the
  plan template's checklist for paginated fetches.
- The frontend reviewer rule ("any file under `frontend/`") fires on the generated `schema.d.ts` alone. The
  multi-review skill could exclude generated files.

## Manual QA

The walkthrough runs on your real DB (murat + hamel). The `/qa checks` run on an isolated stack seeded with
`make seed-fixtures`, which now includes `hamel_description_rss.xml`.

### Walkthrough
Run by the user 2026-12-18: all four good. Step 2 was re-run after step 8 (homepage-only stubs now link to their articles).
- [x] `make migrate` (applies `53a0348f1ae1`, which clears the cached feed headers), then `make dev` + `make dev-fe`.
      Open http://localhost:5173 and press Refresh. Every feed reports `ok` (none says "not modified"), because
      each one was fetched in full.
- [x] Open Hamel's Blog in the sidebar and click a recent post (e.g. "A Field Guide to Rapidly Improving AI
      Products"). The whole post shows, code blocks and images included. Then open "Stop Saying RAG Is Dead": its
      "Open original" link goes to `hamel.dev/notes/llm/rag/not_dead.html`, and the page shows the article text.
      "Thoughts On A Month With Devin" links to answer.ai. "Do Automated Evals Work?" shows only its summary
      (its page is a JavaScript redirect), but its link goes to parlance-labs.com.
      (First run 2026-12-18: the RAG item linked only to hamel.dev, which became open point 6 and step 8. Re-check.)
- [x] Find murat's feed id: `curl -s localhost:8000/api/feeds | jq '.[] | {id, title}'`. Then
      `curl -s -X POST localhost:8000/api/feeds/<id>/backfill`. After a few seconds it returns
      `{"feed_id": <id>, "new": ~828, "updated": 0}`.
- [x] Back in the browser, open murat's feed page and go to its last page (`?page=35` or so). The oldest posts
      are from the blog's early years, about 850 in total. Running the backfill again returns `"new": 0` at once.

### /qa checks
/qa run 2026-12-18 at 5479845: re-run after step 8; all 8 pass (details below, new check last). Earlier run at 811bd6f:
- [x] Fixture "Hamel's Blog (descriptions)": "A Field Guide to Evals" and "Why Benchmarks Mislead" open as full
      articles, each with a code block. "Stop Saying RAG Is Dead" shows its one-line summary only. (QA: docs 1 and 2 render the full body with one `<pre>` each; doc 3 shows only its summary, no `<pre>`. `/var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa/screens/1-field-guide.png`, `1-rag-stub.png`)
- [x] Fixture teaser "Judges That Agree With Humans" (its article page can't be fetched offline) has
      `content_status: "failed"` in `GET /api/documents/<id>`, and its page shows the excerpt "A short teaser for
      a post that lives on the site." with no error. (QA: API `content_status: failed`, `content_html: null`, excerpt as expected; the page shows the excerpt and "Read the full article on the site", no error text. `/var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa/screens/2-failed-teaser.png`)
- [x] After seeding, the murat fixture feed has `adapter` `blogger` and both hamel fixture feeds `generic` (check
      the temp DB with `sqlite3`; the API doesn't expose `adapter`).  (QA: sqlite: feed 3 murat `blogger`; feeds 1 and 2 hamel `generic`)
- [x] `POST /api/feeds/<hamel fixture id>/backfill` → 409 `{"detail": "Feed has no backfill"}`;
      `/api/feeds/99999/backfill` → 404; a removed feed → 409 "Feed was removed". (QA: 409 `{"detail":"Feed has no backfill"}`; 404 `{"detail":"Feed not found"}`; removed feed 2 → 409 `{"detail":"Feed was removed"}`)
- [x] `POST /api/feeds/<murat fixture id>/backfill` → 502 with an error `detail` (the real client can't fetch
      `fixture://` URLs), and the feed's `backfill_state` is still empty, so nothing was half-saved. (QA: 502 `{"detail":"UnsupportedProtocol: Request URL has an unsupported protocol 'fixture://'."}`; `backfill_state` still `{}`)
- [x] `/docs` lists `POST /api/feeds/{feed_id}/backfill` with its 200 body (`feed_id`, `new`, `updated`) and its
      404/409/502 responses.  (QA: openapi lists 200/404/409/422/502; `BackfillResponse` has `feed_id`, `new`, `updated`)
- [x] Layout: on a full hamel fixture article, the code block stays inside the reading column (scrolls rather than
      overflowing), with no console errors or warnings. (QA: at 1440px the `<pre>` right edge is 1146 = the column's right edge, `overflow-x: auto`, page scrollWidth 1440 = viewport; console only Vite debug and the React DevTools hint. `/var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa/screens/7-pre-layout.png`)
- [x] Offline, the fixture site-URL stubs ("Stop Saying RAG Is Dead", "Inspect AI…") still link to
      `https://hamel.example.com/` and show their summary: the fixture homepage can't be fetched, and that doesn't
      break the seed or the page. (QA at 5479845: seed logged `site page https://hamel.example.com/: HTTP 404` and finished `ok`; docs 3 and 4 are `stub` with url `https://hamel.example.com/` and their excerpts; the RAG page's "Open original" href is `https://hamel.example.com/`, no console errors. `/var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa/screens/8-rag-offline.png`)

Explainer: ~/explainers/2026-12-18-T-017-second-feed-quirks.html at 5479845
