---
id: T-031
title: "Link resolution: linked articles and candidate feeds (backend ingestion)"
milestone: M7
status: done
blocked_by: []
---

## Goal
Turn links in followed-feed articles into documents, so linked articles can be suggested. First-order only:
links are taken from articles of followed (`active`) feeds, never from linked articles.

## Scope
- `document_link` table: `from_document_id`, `url` (normalized), `status` (`article` | `no_feed` |
  `not_article` | `skipped` | `failed`), `target_document_id` (nullable). Links to the article's own site are
  stored too.
- Resolution per distinct URL, never fetched twice (a URL already resolved anywhere is reused):
  1. Already a document (any feed, by URL): record the edge only.
  2. Domain on the skip list (from T-030): `skipped`.
  3. Fetch the page. No `<link rel="alternate">` feed: `no_feed`, ignored. Under 150 words extracted:
     `not_article`.
  4. Otherwise get or create the feed (`status=candidate`, not polled) and create the document with
     `source=link` and `feed_id` set to it. Content from the feed entry if the URL is in the feed, else the
     trafilatura extract.
- Runs in the poller after refresh, on new followed-feed articles; plus a backfill over the scope chosen in T-030.
  Polite fetching: a thread pool limited per host, the existing HTTP client.
- Linked articles are scored whatever their date (exception to the 2022-11-01 cutoff, Q-13, for `source=link`).
  A recent link is already a sign the article matters.
- Following a candidate feed (existing `POST /api/feeds` flips it to `active`): feed ingestion must match
  existing documents by URL as well as dedupe key, or a linked article and its feed entry (guid key) duplicate.
  Once followed, its articles become eligible for link extraction.

## Out of scope
- Links from linked articles (second order). Feedless documents (non-feed links are ignored, so the partial
  unique index in architecture.md "Sketched, not built" isn't needed). LLM link classification. Declining
  suggested feeds (Q-11, deferred).

## Open points (settle in /plan-ticket)
- Feed discovery on the page only, or also the site root and common paths (`/feed`, `/rss.xml`) when the page
  has no `<link rel="alternate">`. Recommend page then site root, no path guessing. T-030 measured it: 14 of 115 `no_feed` hosts advertise a feed at `/`, about 8 of them real blogs.
- `published_at` for a linked article not in its feed: trafilatura's date, else undated.

## Carried over
From T-030 (settled 2026-12-23; numbers and reasoning in T-030 `## Findings`):
- Backfill scope: every followed-feed article from 2022-11-01 on (~1,800 URLs to fetch, ~380 linked
  articles), then new articles at each poll (~34 linked articles a month).
- Skip list (a domain and its subdomains): `wikipedia.org`, `gist.github.com`, `github.com`, `huggingface.co`,
  `arxiv.org`, `doi.org`, `dl.acm.org`, `aclanthology.org`, `usenix.org`, `googleusercontent.com`,
  `substackcdn.com`, `x.com`, `twitter.com`, `t.co`, `linkedin.com`, `youtube.com`, `youtu.be`. Add
  `news.ycombinator.com`, `lobste.rs`, `archive.is`, `pypi.org`, `bsky.app`, `amazon.com` and
  `scholar.google.com` if site-root discovery is built.
- Path rules: skip `.png .jpg .jpeg .gif .webp .svg .pdf .mp4 .zip`; reject an empty path, `/`, or a path
  ending in `/blog` (homepages and blog indexes pass the feed + 150-word test).
- Expect ~21% `article` after the skip list, and ~75% of those to be real posts. Recheck with
  `planning/spikes/t030_links.py --no-skip`.

## Plan

Nothing user-visible in the UI beyond linked articles starting to appear in lists (Suggestions once scored;
All feeds too until T-032, see open point 4). The rest is backend: a table, a poller pass, a scoring tweak.

Design in one paragraph: `document_link` is both the edge list and the work queue. A pass has two phases.
**Extract** (no network, one transaction): for each followed-feed article not yet extracted, parse the links in
its `content_html`, insert one `document_link` row per distinct URL, decided on the spot where possible (already
a document → `article` + target; skip list / path rule / own site → `skipped`; URL resolved before → copy that
row's status and target), else `pending`; stamp the article `links_extracted_at`. **Resolve** (network): every
distinct `pending` URL, grouped by host, one worker per host on `map_in_sessions` (8 workers, so at most one
request per host at a time); each URL fetches first, then writes in a short transaction (feed get-or-create,
document, `UPDATE document_link SET status, target WHERE url = ?`) and commits. A stopped or crashed pass leaves
`pending` rows that the next pass picks up. Backfill is just the first pass: the extract query is "active feed,
`published_at` >= 2022-11-01, has `content_html`, `links_extracted_at` null", which is the T-030 scope and also
every new article afterwards.

1. **Schema.** `models/link.py`: `DocumentLink` (`id`, `from_document_id` fk `ON DELETE CASCADE`, `url`
   normalized, indexed, `status` `str_enum(LinkStatus)` = `pending | article | no_feed | not_article | skipped |
   failed` (`pending` is new: the queue), `target_document_id` nullable fk, `created_at`/`updated_at`, unique
   `(from_document_id, url)`). `document.links_extracted_at` (`UTCDateTime`, null). Alembic migration
   (autogenerate, read by hand). Tests: models match migrations (existing test); deleting a document deletes
   its outgoing links (cascade).
2. **Link rules, pure** (`ingestion/links.py`): `page_links(html, base_url) -> set[str]`: absolute http(s)
   `<a href>`s, normalized (`normalize_url`), the article's own URL dropped. `skip(url, from_url) -> bool`:
   domain on the skip list (domain or subdomain; the T-030 list, plus the extra seven if open point 1 lands as
   recommended), a non-HTML extension, an empty path, `/`, or a path ending in `/blog`, or the same host as the
   linking article (`www.` ignored; open point 3). Tests: relative and protocol-relative links resolve;
   `mailto:`/`javascript:` and fragments-only drop; `x.wikipedia.org` skips but `notwikipedia.org` doesn't;
   `/img.PNG`, `/`, `/blog`, `/blog/` skip, `/blog/post` doesn't; same-host links skip.
3. **Page metadata** (`ingestion/extract.py`): `page_meta(page, url) -> PageMeta(title, author, published_at)`
   via `trafilatura.extract_metadata`; date as UTC midnight, unparseable/missing → None. Tests: a fixture page
   with a date and title; a page without a date gives `published_at` None.
4. **Repos.** `repos/link.py` `DocumentLinkRepo`: `add`, `resolved(urls) -> {url: (status, target_id)}` (any
   non-pending row), `pending_urls()`, `set_status(url, status, target_id)` (all rows with that URL).
   `DocumentRepo`: `pending_link_extraction(since)` (the extract query above, `content_html` undeferred),
   `ids_by_url() -> {normalized url: id}` (shortcut: whole-table scan per pass, fine at ~2-3k documents; index
   a normalized URL column if it grows), `link_document_by_url(feed_id, url)` (a `source=link` document of the
   feed whose normalized URL matches). Tests per method, real temp SQLite.
5. **Feed discovery shared** (`services/feed.py`): pull the page → `<link rel="alternate">` → first that
   parses loop out of `FeedService._find_feed_url` into `discover_feed(client, fetched) -> (feed_url, FeedData)
   | None`, plus the site-root fallback used only by links (open point 1). `FeedService.add` behavior unchanged
   (its tests stay green, no root probing for manual adds).
6. **`LinkService`** (`services/links.py`): `extract_pending()` and `resolve_pending(stop)`, plus
   `run(stop)` = both. Resolving one URL: fetch the page (`FeedFetchError` → `failed`); after redirects, if the
   final URL is already a document → `article` edge; trafilatura extract < 150 words → `not_article`; no feed
   on the page (then the root) → `no_feed`; else get the feed by URL or create it as `candidate` (title and
   site URL from the parsed feed, never refreshed), and under that feed's lock (`_feed_locks`, made public as
   `feed_lock`) find-or-create the document: entry in the feed matching the URL → same `dedupe_key` the feed
   refresh would compute, content `process(entry)`, falling back to the page extract for a stub; not in the feed
   → key = normalized URL, content = the extract, title/author/date from `page_meta`. `source=link`,
   `feed_id` = that feed whatever its status (an existing `active`/`removed` feed is reused as is). An
   `IntegrityError` (two hosts racing on one new feed) rolls back and retries once; any other exception is
   logged and recorded as `failed`, so a bad page never loops every tick. Stop is checked between URLs.
   Tests (fake HTTP via `MockTransport`, real DB): each status path; an entry found in the feed gets the
   feed's key and content; a page not in its feed gets extract content and the trafilatura date; a second
   article linking the same URL reuses the result with no second fetch; two links to one blog create one
   candidate feed; an existing feed is reused, not duplicated; an existing document by URL gives an edge only;
   articles of candidate feeds and pre-cutoff articles aren't extracted (first order, T-030 scope); a page
   with no `<link>` but a feed at `/` resolves; a fetch error is `failed` and isn't retried; setting stop
   leaves the rest `pending` and a second pass finishes them.
7. **Following a candidate doesn't duplicate** (`services/ingestion.py` `_store`): when the key lookup misses,
   fall back to `link_document_by_url(feed.id, entry.url)`; a hit is treated as the existing row and its
   `dedupe_key` is set to the feed's. Tests: follow a candidate whose linked article was created from the
   extract (URL key) → the refresh updates that row, no duplicate, key now the guid; the site-URL stub case
   is untouched (fallback only matches `source=link`).
8. **Scoring exception** (`repos/rating.py` `needing`): with `since`, include `source=link` documents whatever
   their date (undated too). Tests: a 2019 and an undated linked article are pending; a 2019 feed article
   still isn't.
9. **Poller** (`services/ingestion.py` `poll_feeds`): after refreshes and backfills, `LinkService.run(stop)` in
   its own try (a failure logs and scoring still runs), before scoring so new linked articles score in the same
   tick. Tests: a tick turns a new article's link into a linked article and scores it; a link pass that raises
   doesn't stop scoring.
10. **Docs**: architecture.md (`document_link` and `links_extracted_at` move from "Sketched" to built; an
    "Link resolution" part in "Ingestion flow"; the cutoff exception in "LLM cutoff"); decision-log rows for the
    settled points. Verification: run a pass on the worktree's copy of the real DB, compare counts with T-030
    (~21% `article` of fetched, ~380 linked articles), note them in the Build log.

Resolves: nothing open (Q-13's exception was logged 2026-12-23 at M7 planning). No layer or sync exceptions:
`LinkService` is a service over repos and the feed client, like `IngestionService`.

### Open points
1. **Feed discovery: page only, or page then site root?** (a) page only; (b) page, then `/` when the page has
   no `<link rel="alternate">`; (c) also guess `/feed`, `/rss.xml`. T-030: 14 of 115 `no_feed` hosts advertise
   a feed at `/`, about 8 real blogs (~+4 pts of hits), but aggregators would start passing, hence the seven
   extra skip domains. **Recommend (b)** with the extra skip list: real blogs that forget the tag on post pages
   are common, path guessing adds requests for little.
   *Settled 2026-12-23: (b), page then site root, with the seven extra skip domains.*
2. **`published_at` for a linked article not in its feed.** (a) trafilatura's page date, else undated; (b)
   always undated. **Recommend (a)**: sorting by "newest" and the library dates need it, and undated linked
   articles still get scored (step 8).
   *Settled 2026-12-23: (a), trafilatura's date, else undated.*
3. **Own-site links** (a feed article linking its own blog). The ticket says store them. (a) store, link to an
   existing document if there is one, else `skipped` with no fetch; (b) resolve them like any link (would fetch
   every tag/about/archive link and create `source=link` documents in followed feeds for old posts). **Recommend
   (a)**: T-034's graph wants self-citations between known articles, and old posts of followed blogs are a
   feed-backfill job, not link suggestions.
   *Settled 2026-12-23: (a), stored, matched to existing documents, else `skipped` with no fetch.*
4. **Linked articles in All feeds until T-032.** Today's lists hide only `removed` feeds' articles, so between
   this merge and T-032's, linked articles also show in All feeds (and the article page shows them without a
   feed in the sidebar). (a) accept, T-032 is next; (b) pull T-032's "All feeds = followed only" filter into
   this ticket. **Recommend (a)**: keeps this ticket backend ingestion only; nothing breaks, it's just noisier.
   *Settled 2026-12-23: (a), accept until T-032.*
5. **Backfill runs as the poller's first pass**, not a separate command. The first tick after merge fetches
   ~1,800 URLs (minutes; that tick's scoring waits for it), then scores ~380 linked articles (T-030's cost
   estimate). (a) as planned; (b) a `make links` command with a count and confirm, like `make score`, and the
   poller only does new articles. **Recommend (a)**: the scope is settled and small, and stop/restart is safe.
   *Settled 2026-12-23: (a), the poller's first pass is the backfill.*
6. **`failed` is final.** "Never fetched twice" means a timeout or 5xx is never retried. (a) final (shortcut
   comment); (b) retry `failed` older than a day. **Recommend (a)** for now: T-030 saw 4% failed.
   *Settled 2026-12-23: (a), `failed` is final for now.*

*Go-ahead 2026-12-23*

## Build log
- **Step 1** Schema: `models/link.py` (`DocumentLink`, `LinkStatus`), `document.links_extracted_at`, migration
  `590e9ed3076d` (autogenerated, read: matches). Red: `test_deleting_a_document_deletes_its_outgoing_links`
  failed on the missing model import (a model can't fail any other way), then passed. `target_document_id` is
  `ON DELETE SET NULL` and indexed (T-032's `linked_from` reads by it); not in the plan, no behavior change.
- **Step 2** `ingestion/links.py`. Red: 17 tests (`page_links`, `skip`) failed on `NotImplementedError` stubs.
  Added: a malformed href (`http://[bad`) is dropped, not raised.
- **Step 3** `extract.page_meta` (`trafilatura.extract_metadata`, 2.4.0). Red: the two `page_meta` tests failed
  on a stub.
- **Step 4** `DocumentLinkRepo` (`add`, `resolved`, `pending_urls`, `set_status`), `DocumentRepo.find_by_url`,
  `pending_link_extraction`. Red: `TypeError`/`AttributeError` on the missing methods. Deviation:
  `find_by_url(url, feed_id=, source=)` replaces the unused `get_by_url(feed_id, url)` (one URL lookup for the
  extract phase, the resolver and the refresh fallback) instead of a separate `ids_by_url` map and
  `link_document_by_url`: an indexed query per URL is fast enough and has no stale map to keep in step.
- **Step 5** `services/discovery.py`: `discover_feed(client, page, url, site_root=)` and `is_feed`, used by
  `FeedService._find_feed_url` (unchanged behavior, its tests green). Red: 4 discovery tests on a stub.
  Deviation: its own module, not `services/feed.py`, because `LinkService` imports it and `services/feed.py`
  imports `services/ingestion.py` (would cycle once the poller calls `LinkService`). Root fallback runs when no
  page link yields a feed (also when the links exist but are broken). Tests share a `FakeWeb` in `conftest.py`.
- **Step 6** `services/links.py` `LinkService` (`run`, `extract_pending`, `resolve_pending`). Red: the 11
  planned tests failed on `NotImplementedError` stubs; added a 12th (a parser crash on one page is `failed`,
  the others resolve). `services/ingestion.py`'s `_feed_locks`/`_fill` became public `feed_locks`/`fill`.
  Deviations: the 150-word check runs before feed discovery (it costs no requests), so a short page without a
  feed is `not_article`, not `no_feed`; a stop raises `StoppedError` like the other poller jobs.
  `tests/services/test_discovery.py` renamed `test_feed_discovery.py` (pytest basename clash).
- **Step 7** `IngestionService._store`: a key miss falls back to `find_by_url(feed_id, source=link)` and the hit
  takes the feed's key. Red: `test_following_a_candidate_updates_its_linked_article_instead_of_duplicating_it`
  got `(new, updated) == (1, 0)`. A linked article made from the extract has no `source_updated_at`, so a dated
  entry rewrites it with the feed's content; triage and `source=link` stay. Also tested: the fallback never
  merges two feed entries sharing a URL.
- **Step 8** `RatingRepo.needing`: with `since`, `source=link` documents count whatever their date. Red: the
  new test got `set()` for a 2019 and an undated linked article. `make score --since` follows the same rule.
- **Step 9** Poller runs `LinkService.run(stop)` after refreshes and backfills, in its own try, before scoring.
  Red: the tick test found no linked article (`NoResultFound`); the failing-pass test had no `LinkService` to
  patch. Deviation: `poll_feeds` and `TICK` moved from `services/ingestion.py` to a new `services/polling.py`
  (`links.py` imports ingestion's `feed_locks`/`fill`, so ingestion importing `LinkService` would cycle; the
  poller coordinates three services anyway). `main.py` and `test_polling.py` import from there.
- **Step 10** Docs: architecture.md (`document_link` and `links_extracted_at` under "Built in M7", "Link
  resolution" in "Ingestion flow", the scoring exception in "LLM cutoff", `poll_feeds` in
  `services/polling.py`). Verification: one `LinkService.run()` on the worktree's copy of main's DB (11 feeds,
  1,326 documents), 449 s:
  - 525 articles read; links: `skipped` 5,284 (4,603 URLs), `article` 1,923 (1,089 URLs), `no_feed` 680
    (576), `not_article` 253 (224), `failed` 99 (94). 1,320 of the `article` edges point at followed-feed
    articles (cross-blog citations for T-034).
  - ~1,440 URLs fetched (T-030 expected ~1,800); **548 linked articles** in 291 candidate feeds (T-030: ~380),
    a hit rate of ~38% of fetched against T-030's 21% ±6. Likely causes: the site-root fallback (T-030 estimated
    +4 pts), and T-030's sample counting URLs that `skip`'s own-site rule and the already-a-document check now
    settle without fetching. 101 are pre-cutoff, 15 undated. A sample of 25 looked like T-030's ~75% real posts
    (non-posts: a product page, a tag page, a homepage under `~user/`). Top candidates: sebastianraschka.com 44,
    epoch.ai 39, ampcode.com 29.
  - Cost of scoring them at T-030's prices: ~$0.04 (548 × ~2k tokens on Decisions `gpt-6-luna`).
  - trafilatura logs `ERROR` for non-HTML pages the path rules don't list (`.csv`, `.odp`); they end
    `not_article`, nothing breaks.

## Review
`/multi-review` of PR #32 (bugs, ponytail, spec; no frontend changes). Every fix has a test that failed first.

Fixed:
- An own-site `skipped` row was reused when another blog linked the same URL, so that link was never fetched
  (ponytail, spec). `DocumentLinkRepo.resolved` now ignores `skipped`; `set_status` got a guard comment on
  why it touches only `pending` rows.
- The new linked document was flushed under the feed lock but committed after it, so a refresh of that feed
  right then could miss it (duplicate or busy error) (bugs). It now commits under the lock, with its status.
- `_feed` committed a new candidate before its document, so a failure left an empty candidate (ponytail, spec,
  bugs). It now flushes; the feed commits with the document or rolls back with it.
- `skip()` wasn't applied after redirects: a shortener to github.com, or a dead post redirecting to a homepage,
  became a linked article (bugs). A redirected URL is now checked against the skip rules (`skip(final, None)`).
- A write error on one URL aborted the whole resolve pass (bugs). `_host` catches it per URL; the URL stays
  `pending`.
- Links to `localhost` or IP-literal hosts were fetched (bugs, ponytail). `skip()` drops them.
- Ticket references in comments ("From T-030") removed; the "resolved" log line now says "queued" (bugs).

Dropped:
- "`source=link` documents in active feeds have their links mined: second order" (ponytail). The ticket says a
  followed candidate's articles become eligible, and only active feeds are mined, so links can't chain through
  candidates. Guard docstring added on `pending_link_extraction`.
- "`ON DELETE SET NULL` leaves `article` rows without a target that get reused" (spec): nothing hard-deletes
  documents.
- "T-035 frontend files bundled in" (spec): diffed against a stale local `main`; the PR has no frontend files.

The verification counts in step 10 predate these fixes (own-site and redirect changes move a few links between
`skipped` and the rest); not rerun.

### Lessons
- The commit-outside-the-lock bug came from copying the refresh's lock but not its rule (commit inside it).
  When reusing a lock, reuse the whole protocol, and say so in the comment next to it.
- Context-dependent statuses (own-site `skipped`) don't belong in a per-URL cache. Worth asking of every cached
  result: is it a property of the key alone?
- Workflow: reviewers diff against local `main`, which can be stale in a worktree. `/multi-review` should pass
  `gh pr diff` or `origin/main...HEAD` explicitly.

## Manual QA
Run from the worktree (`/Users/chris/Projects/blog_aggregator-t-031`): its `data/app.db` is a copy of main's
DB and already holds one link pass (step 10), so the first tick is short. API http://localhost:8006, frontend
http://localhost:5179.

### Walkthrough
1. [x] `sqlite3 data/app.db "select status, count(*) from document_link group by 1"`: every status has rows,
   no `pending`. `select count(*) from feed where status='candidate'`: ~290.
2. [x] `make dev` and `make dev-fe`. Within a minute the API log shows `links: N URLs queued on M hosts`, then
   scoring for the linked articles (~550, about $0.04 on the Decisions API). No tracebacks.
3. [x] Open Suggestions (http://localhost:5179/). Among the scored rows are articles from blogs you don't follow
   (sebastianraschka.com, epoch.ai, ampcode.com). The feed sidebar still lists only your 11 feeds.
4. [x] Open one of them: the article page shows its text (from the page or its feed), title and date.
5. [x] Follow a candidate: `curl -s -X POST localhost:8006/api/feeds -H 'content-type: application/json' -d
   '{"url": "https://sebastianraschka.com/rss_feed.xml"}'` → `200` (refollowed), and the feed shows in the
   sidebar. `sqlite3 data/app.db "select url, count(*) from document where feed_id=(select id from feed where
   feed_url='https://sebastianraschka.com/rss_feed.xml') group by url having count(*) > 1"` prints nothing
   (its linked articles were adopted, not duplicated).

*Walkthrough ticked 2026-12-23 (user: all good).*

### /qa checks
/qa run 2026-12-23 at f85a0b7:

1. [x] Fresh DB: `alembic upgrade head` creates `document_link` and `document.links_extracted_at`;
   `downgrade -1` then `upgrade head` round-trips. (QA: schema and column present; downgrade dropped the
   table, upgrade restored it)
2. [x] Seeded fixtures (`make seed-fixtures`) plus one `LinkService.run()` with real network: links recorded for
   post-cutoff articles only, every row settled (no `pending`), no traceback in the output. (QA: fixture feeds
   seed as `paused`, and the first run correctly mined nothing (0 queued); set `active` in the QA DB only, then:
   6 of 6 post-cutoff feed articles extracted, 0 pre-cutoff; skipped 71, article 4, not_article 2, no_feed 1, no
   pending; 15 requests for 5 URLs; 2 linked articles (cacm.acm.org, foundation.tlapl.us) in 2 candidate
   feeds; the new linked article in its candidate feed was not mined; no traceback, no ERROR)
3. [x] After that pass, `GET /api/feeds` lists only followed feeds (no `candidate`), and `GET /api/documents`
   total equals feed + link documents of non-removed feeds (linked articles show in All feeds until T-032,
   settled). (QA: `GET /api/feeds` 200 with the 3 fixture feeds only; `GET /api/documents` total 13 = 13
   documents of non-removed feeds, ids 12 and 13 (linked) included)
4. [x] A second `LinkService.run()` makes no requests (nothing to extract, nothing pending). (QA: `0 URLs
   queued on 0 hosts`, 0 requests)
5. [x] UI: All feeds and a linked article's page render with no console errors or warnings; the linked
   article's page shows its extracted text. (QA FAIL: renders, no console errors, All feeds lists it, 34.7k
   chars of text (/var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-6/screens/5a-all-feeds.png, 5b-linked-article.png); but the date reads **Aug 31, 2023** for a page
   dated 2023-09-01: `page_meta` stores a date-only value as UTC midnight, which shows as the day before west of
   UTC)
6. [x] Following a candidate with `POST /api/feeds` returns 200 `refollowed` (fixtures can't refresh offline, so
   the adoption itself is covered by `test_following_a_candidate_updates_its_linked_article_instead_of_duplicating_it`
   and walkthrough step 5); the candidate leaves the candidate list and joins `GET /api/feeds`. (QA: `POST`
   with `https://foundation.tlapl.us/index.xml` → 200, `status: active`, `last_fetch_status: ok` (the refresh
   fetched the real feed); it is in `GET /api/feeds`; 3 feed documents added, linked article 13 kept, no URL
   twice)

/qa run 2026-12-23 at f522e5d (after the check 5 fix: date-only page dates stored at 12:00 UTC):
- Check 5 now **passes**: the AWS article reads **Sep 1, 2023** with the browser in America/Los_Angeles and in
  Asia/Tokyo; All feeds lists it, 34.7k chars of text, no console errors.
- Checks 2 and 4 re-run on a fresh QA DB: same counts (article 4, not_article 2, no_feed 1, skipped 71, no
  pending; 15 requests, then 0 on the second pass).
- Checks 1, 3 and 6 carried from the run at 86e24ff: the fix touches only `extract.page_meta`.
- Side effect to know: a `make seed-fixtures` without the QA env var seeded the worktree's `data/app.db` (3
  paused fixture feeds, 11 documents, nothing mined); deleted again. The worktree DB's linked articles with a
  midnight `published_at` (407) were moved to 12:00 to match the fix; main's DB is untouched.

Explainer: ~/explainers/2026-12-23-T-031-link-resolution.html at 7016f7b

## Merge notes
- **After merging, run `make migrate` in the main checkout** (adds `document_link` and
  `document.links_extracted_at`), then start the app as usual. The first poller tick is the backfill: about
  7-8 minutes of fetching (~1,400 URLs), then scoring of ~550 linked articles (~$0.04). Nothing else to trigger.
- Carried to T-032: linked articles show in All feeds until its "followed feeds only" filter lands (settled);
  `document_link.target_document_id` is indexed for `linked_from`.
- Known limits left as `shortcut:` comments: `failed` is never retried; feed URLs match exactly, so a followed
  feed spelled differently (trailing slash) can get a duplicate candidate; `find_by_url` matches only the stored
  URL with or without a trailing slash.

