---
id: T-009
title: RSS → DB ingestion (single feed)
milestone: M2
status: in-progress
blocked_by: [Q-08]
---

## Scope
- Ingestion service: fetch feed → parse → dedupe on guid/link → (extract full text if needed, per T-003) → store
- Seed with one feed (murat)
- Trigger: manual refresh endpoint + on startup (Q-08 lean); idempotent re-runs
- Backfill: whatever the feed exposes; deeper backfill (archive crawling) is a separate later ticket

## Acceptance
- [ ] Running ingestion twice creates no duplicates
- [ ] Tests with a fixture feed (no network in unit tests)

## Carried over
- Logging setup per docs/architecture.md#logging: stdlib logging to stdout + rotating `data/logs/app.log`,
  restore the `BLOG_AGG_LOG_LEVEL` setting (removed in T-005 because it was unused).
- Decide httpx vs httpx2 for the feed client (T-005 switched the test dependency to httpx2 because Starlette
  deprecated httpx in TestClient). Record the decision in docs/architecture.md.
- From T-015: a seed or fixture command (realistic feeds and documents in a DB) so `/qa` can check data states
  without live feeds.
- From T-016: run this ticket with `/orchestrate` (its first real run). In Lessons, note misdetected stages,
  gates that came too early or late, and whether a stop after review would have helped. Also review the
  test-first trial here (T-008 Lessons) before making it mandatory.

## Plan
Ingest one feed (murat, Blogger Atom, full content per T-003) end to end, following architecture.md "Ingestion
flow": `FeedClient.fetch` → `generic` adapter parse → dedupe key → upsert → content processing → feed fetch
status → commit. Triggered by `POST /api/feeds/{id}/refresh` and, in the background, on startup for stale feeds.

**User-visible:** the refresh endpoint (`/docs`, curl), the seed commands, documents appearing in the DB, log
output in the terminal and `data/logs/app.log`. No frontend (T-011 shows the articles).

**Decided in the plan (technical, one clear answer):**
- HTTP client: **httpx2** for the feed client too (already in the tree for TestClient; one HTTP library, and
  Starlette points to it). Moves from the dev group to main dependencies. Recorded in architecture.md.
- New deps: `feedparser` (D-04), `nh3` (sanitize, per D-08), `httpx2`. Plain text via stdlib `html.parser`
  (no trafilatura: murat has full content).
- Concurrency: a startup refresh and a manual refresh of the same feed could race on insert (unique
  `(feed_id, dedupe_key)`). A process-wide lock in `IngestionService` serializes refreshes; one user, a few feeds.
- Startup refresh runs in a daemon thread with its own session, so the API starts at once. "Stale" = never
  fetched or `last_fetched_at` older than 60 min (a constant now; the M3 scheduler interval replaces it).
  Setting `BLOG_AGG_REFRESH_ON_STARTUP` (default true) so tests and `/qa` never hit the network.

### Steps
1. **Logging** (carried over). `logging_setup.py`: stdout + `RotatingFileHandler` (5 MB × 3) at
   `<repo>/data/logs/app.log`; settings `log_level` (`BLOG_AGG_LOG_LEVEL`, default `INFO`) and `log_dir`;
   called from the app lifespan. `.env.example` updated. Tests: configuring writes a record to the file in
   `log_dir`; the level setting filters lower records; configuring twice doesn't duplicate handlers.
2. **Feed client** `clients/feed.py`: `fetch(url, etag, last_modified) -> FetchResult(status_code, content,
   etag, last_modified)`; sends conditional headers, follows redirects, timeout, generic User-Agent; raises
   `FeedFetchError` on network errors and non-2xx/304. Tests (httpx `MockTransport`, no network): sends
   If-None-Match/If-Modified-Since when given; a 304 comes back as not-modified with no content; 200 returns
   body and new caching headers; a 500 and a connection error raise `FeedFetchError`.
3. **Adapter + content (pure)** `ingestion/types.py` (`EntryData`), `ingestion/adapters/generic.py`
   (feedparser → `FeedData` with feed title/site URL + `[EntryData]`), `ingestion/dedupe.py`,
   `ingestion/content.py`. Fixtures: a trimmed real murat Atom feed (3–4 entries) and a small hamel-style RSS
   with a site-URL guid/link stub. Tests: murat fixture parses to N entries with guid, url, title, author,
   timezone-aware `published_at`/`source_updated_at`, full HTML content; feed title and site URL come through;
   dedupe key is the guid; a guid equal to the site URL falls back to the normalized link; link also the site
   URL falls back to `sha256(feed_id, title, published_at)`, stable across calls; content processing strips
   `<script>`/event handlers, produces plain text and word count, marks `full`; an entry with only a summary is
   `stub` and keeps the summary as excerpt; a malformed feed raises a parse error (feedparser `bozo` with no
   entries).
4. **Ingestion service** `services/ingestion.py` (`IngestionService.refresh(feed) -> RefreshResult(status,
   new, updated)`), `DocumentRepo` gains nothing new beyond `get_by_dedupe_key`/`add` if possible. Tests (real
   temp SQLite + fake client returning the fixture): first refresh stores all entries with `source=feed` and
   content; **a second refresh creates no duplicates**; an entry whose `updated` changed is updated in place,
   unchanged ones untouched; 304 stores nothing and still sets `last_fetched_at`; etag/last_modified saved
   for next time; fetch error or parse error sets `last_fetch_status=error` + `last_fetch_error`, keeps
   existing documents, and is committed (not rolled back with the documents); feed title/site_url filled
   from the feed when empty; `refresh_stale` refreshes only active feeds that are stale and continues past a
   failing feed.
5. **API** `POST /api/feeds/{id}/refresh` → `RefreshResponse {feed_id, status, new, updated, error}`; router
   → service only, wired in `deps.py`. Startup refresh thread in the lifespan when `refresh_on_startup`.
   Tests (TestClient, fake client via dependency override): 200 with counts; unknown id 404; fetch failure 502
   with the error recorded; removed feed 409 (see open point 2); app startup with `refresh_on_startup=false`
   makes no fetch; with it true, stale active feeds get refreshed (fake client). `make gen-api`.
6. **Seed commands** (also covers the T-015 carry-over): `python -m blog_aggregator.seed` (`make seed`):
   adds the murat feed if missing, idempotent. `make seed-fixtures`: adds feeds from `backend/tests/fixtures`
   and ingests them through the real service with a file-backed client, so `/qa` gets realistic documents
   with no network. Tests: seeding twice leaves one feed; seed-fixtures produces documents for each fixture
   feed.
7. **Verification**: `make check`; one live run against murat (`make seed`, start the app, `curl` refresh
   twice, count rows unchanged on the second run); check the log file. Docs: architecture.md (httpx2, startup
   refresh, seed), testing.md (seed-fixtures for `/qa`).

Resolves: Q-08 for the POC (manual refresh + refresh-on-startup, as leaned); D-10 partly (generic adapter and
the dedupe fallback chain; Blogger pagination backfill, sitemap and stub extraction stay open).

### Open points
1. **Stub extraction and Blogger backfill scope.** Ticket scope says "extract full text if needed". Murat
   has full content, so nothing needs it here. Options: (a) build trafilatura extraction now with no real feed
   to exercise it; (b) mark stubs `stub`, defer extraction (hamel's real-URL stubs) and Blogger pagination
   backfill to a new ticket T-017 "Second feed: hamel quirks + backfill". **Recommend (b):** ships the
   single-feed POC without speculative code; T-017 gets real fixtures to test against.
   *Settled 2026-12-17: (b).* Stubs are stored as `stub`; extraction and Blogger backfill are in T-017.
2. **Refresh endpoint on non-active feeds.** `POST /api/feeds/{id}/refresh` on a `paused` or `removed` feed:
   (a) allow any; (b) 409 for `removed`, allow `paused`/`candidate` (a manual refresh is an explicit ask);
   (c) only `active`. **Recommend (b):** removed is a delete in the user's eyes; paused only stops polling.
3. **How the murat feed gets into the DB** before T-012's feeds API: (a) `make seed` command (step 6);
   (b) a data migration; (c) a `BLOG_AGG_SEED_FEEDS` setting read at startup. **Recommend (a):** explicit,
   idempotent, doesn't bake data into schema history; T-012 replaces it for real use.
   *Settled 2026-12-17: (a)* `make seed`.
4. **Blocker Q-08 (partial):** take the current lean (manual refresh + refresh-on-startup, scheduling in M3)
   and mark Q-08 resolved for the POC. **Recommend:** yes, take the lean.
   *Settled 2026-12-17: take the lean;* Q-08 resolved for the POC, scheduling stays with M3.

No architecture exceptions needed.

*Go-ahead 2026-12-17*

## Build log
**Step 1** (logging). Red: with a stub `configure_logging`, all 3 tests failed with `FileNotFoundError: .../app.log`
(an import-error red was replaced by a stub first). Green. Deviation: `configure_logging` swaps only its own
handlers instead of `basicConfig(force=True)`, which would also remove pytest's capture handler and uvicorn's.
Test settings point `log_dir` at `tmp_path` so tests never write to `data/logs`. Deps: `httpx2` moved to main
dependencies, `feedparser` and `nh3` added.
**Step 2** (feed client). Red: with `fetch` raising `NotImplementedError`, all 6 tests failed on it. Green.
`FetchResult.not_modified` is `content is None`; a 304 keeps the caching headers sent. `default_http_client()`
sets timeout, redirects and a generic User-Agent; one `FeedClient` lives for the app's lifetime (step 5).
**Step 3** (adapter, dedupe, content). Fixtures: `tests/fixtures/feeds/murat_atom.xml` (real, 3 entries,
fetched 2026-12-17) and a hand-made `hamel_style_rss.xml` (one full post, two site-URL stubs). Red: with
`NotImplementedError` stubs, all 12 tests failed on it. Green. Deviations: an entry with neither link nor id
is skipped; `bozo` only fails the parse when there are no entries (real feeds carry small XML errors); excerpt
is the summary as plain text, capped at 300 chars, falling back to the start of the body (feedparser copies
Atom content into `summary`). `source_updated_at` reads `updated_parsed` without feedparser's deprecated alias
to `published_parsed`.
**Step 4** (ingestion service). Red: with `NotImplementedError` stubs, 15 tests failed on it (12 existing
repo tests passed). Green after one fix: the stale-refresh test only flushed its feeds, and a rollback on the
failing feed discarded them; the rollback was removed (fetch and parse errors happen before any write) and the
test commits its feeds like real use. `FeedRepo.list_stale` added. The service builds its repos from the
session it is given. A module-level lock serializes refreshes. An entry is updated in place only when its
`updated` date changes; RSS stubs without one are never rewritten.
**Step 5** (API + startup refresh). Red: the refresh tests got 404 (no route) and the startup test failed
on the missing `startup_refresh` thread. The unknown-feed 404 and "disabled makes no fetch" tests passed
early by design (guards). Green after one fix: the `client` fixture now depends on `engine`, so every API
test has a schema. `create_app` takes an optional `FeedClient` (tests inject a mock transport); one client per
app, closed on shutdown. Setting `BLOG_AGG_REFRESH_ON_STARTUP` (default true, false in tests). `make gen-api`.
**Step 6** (seed commands). Red: with `NotImplementedError` stubs, both tests failed on it. Green. Seeding
lives in `services/seed.py` (`SeedService`, owns its commits) behind a thin `python -m blog_aggregator.seed
[--fixtures]` entry point; `make seed` and `make seed-fixtures`. Fixture feeds get `fixture://<file>` URLs and
are ingested through the real `IngestionService` with an httpx `MockTransport` that reads
`backend/tests/fixtures/feeds`; the app's real client fails on those URLs, so a later refresh of a fixture feed
records an error instead of fetching. Tried by hand on a scratch DB: 2 fixture feeds `ok`, 6 documents (1 full
+ 2 stubs, 3 full); `make seed` then added the murat feed once.
**Step 7** (verification). `make check` green (64 backend tests). Live run on a scratch DB against the real
murat feed (port 8123, startup refresh off): first refresh `ok, 25 new`; the second got a 304
(`not_modified`, nothing stored); unknown id 404. Then cleared etag/last_modified, aged `last_fetched_at` and
restarted with startup refresh on: the background thread did a full 200 fetch, `ok, 0 new, 0 updated`, 25
documents still, so dedupe and "unchanged entries untouched" hold on real data. Log lines appeared in stdout
and in `app.log` under `BLOG_AGG_LOG_DIR`. Docs: architecture.md (httpx2, refresh endpoint and startup
catch-up, logging), testing.md and the `/qa` skill (seed-fixtures; the QA stack turns startup refresh off and
logs to `QA_DIR`), README and CLAUDE.md commands.

## Review
`/multi-review` on PR #8 (bugs, ponytail, spec; frontend skipped because the only `frontend/` change is the
generated `schema.d.ts`). Each fix below has a test unless noted.

**Fixed**
- Malformed feed URL (`InvalidURL`, `UnicodeError` from an over-long host label) escaped `FeedFetchError`, so
  the endpoint returned 500 and recorded nothing. Confirmed by running it. Now caught. _[bugs]_
- `make seed-fixtures` against the default DB left `active` `fixture://` feeds that failed on every startup.
  They're created `paused` now. _[ponytail]_
- Entries with no http(s) link were stored with a `tag:` URI as their URL. feedparser copies the id into
  `link` itself (`guidislink`), so the fix checks the link's scheme; such entries are skipped. _[bugs]_
- The startup thread could refresh from a stale `Feed` (old etag) after a manual refresh: `refresh` reloads the
  feed inside the lock. _[bugs]_
- A typo in `BLOG_AGG_LOG_LEVEL` crashed startup; the setting is now a `Literal`, rejected at load. _[bugs]_
- Shutdown closed the feed client under a running startup refresh (a traceback per remaining feed); the client
  is left open for process exit in that case. No test: only log noise at shutdown. _[bugs]_
- The seed's httpx client is now closed; the service uses `not_modified`; a plain `if` in the seed CLI. No tests
  (no behavior change). _[bugs, ponytail]_
- Guard comments: only `removed` is refused; rewrites only on a changed `updated` date; `shortcut:` for the
  generic-only adapter. _[spec]_
- Carried to T-017: full posts that only sit in RSS `<description>` become stubs; stubs collapse with no site
  URL; adapter dispatch. _[ponytail, bugs, spec]_

**Dropped**
- A duplicate key within one fetch counts as `updated` (low confidence, counts only). _[bugs]_
- Rotation races when the API and seed CLI share `app.log` (local dev tool, rare). _[bugs]_
- Exceptions other than fetch/parse errors skip the feed bookkeeping: belongs with the M3 scheduler's error
  handling. _[ponytail]_
- Candidate-feed URL matching: already recorded in architecture.md for M7; nothing creates candidate documents
  yet. _[spec]_

## Lessons
- **Stub reds kept the "red" honest again.** Replacing import errors with `NotImplementedError` stubs made every
  red fail on behavior. The plan could name the stub signatures so this costs nothing.
- **Test fixtures that only flush hid a real choice.** The stale-refresh test failed because a rollback
  discarded uncommitted feeds; the rollback turned out to be needless. Fixtures that mirror real state
  (committed rows) catch this earlier.
- **Check library "helpfulness" before trusting a reviewer's fix.** The suggested id fallback would have been
  dead code: feedparser already copies the id into `link`. Running the parser on a two-line feed settled it.
- **A live run belongs in the plan as its own step.** It proved dedupe on real data (a full 200 refetch, 0 new,
  0 updated) where fixtures only proved it on our assumptions.
- **Dev commands that write data need a safe default.** `seed-fixtures` was built for `/qa`'s temp DB but
  defaults to the real one; `/plan-ticket` could ask "what happens if this runs against the default DB?".

## Manual QA
Backend only: no UI yet (T-011 shows the articles). Checks run against the API and the DB.

### Walkthrough
- [ ] `make migrate && make seed`, then `make dev`. Expected: within a few seconds the terminal logs
  `feed 1: ok, N new, 0 updated` (the startup refresh of the murat feed; N is about 25).
- [ ] `curl -s -XPOST localhost:8000/api/feeds/1/refresh`. Expected: `{"feed_id":1,"status":"not_modified",...}`
  (or `ok` with `new: 0`): nothing is duplicated.
- [ ] `sqlite3 data/app.db "select title, word_count, content_status from document order by published_at desc limit 5"`.
  Expected: recent murat posts, `full`, word counts in the hundreds or thousands.
- [ ] `tail data/logs/app.log`. Expected: the same lines as the terminal.
- [ ] Open `http://localhost:8000/docs`. Expected: `POST /api/feeds/{feed_id}/refresh` with 200, 404, 409 and
  502 responses documented.

### /qa checks
/qa run 2026-12-17 at 44a5d2a (API only: the QA frontend couldn't start because the user's Vite on :5173 holds
Vite's per-project lock; T-009 has no UI checks):
- [x] QA stack starts with startup refresh off: `api.log` shows no `HTTP Request` lines after `up`. (QA: 0 `HTTP Request` lines in `api.log` after start; health 200)
- [x] `make seed-fixtures` into the QA DB: 2 feeds, both `paused`, `last_fetch_status=ok`; 6 documents (3 full
  murat, 1 full + 2 stub hamel-style); running it again adds nothing. (QA: ran twice; feeds 1, 2 `paused|ok`;
  documents feed 1: 1 full + 2 stub, feed 2: 3 full; total 6)
- [ ] Fixture documents: hamel full post has no `<script>`/`onclick` in `content_html`, raw HTML kept in
  `content_raw_html`, stubs have an excerpt and no body. (QA FAIL: `content_html` clean and stubs correct, but
  `content_raw_html` equals `content_html`: the fixture's `<script>` and `onclick` are already gone. feedparser
  sanitizes HTML by default, so the raw column isn't raw)
- [x] `POST /api/feeds/<fixture id>/refresh`: 502 with `status: error` and an `UnsupportedProtocol` error; the
  feed row shows `last_fetch_status=error` and the same error; its documents are still there. (QA: `502`,
  `"error":"UnsupportedProtocol: Request URL has an unsupported protocol 'fixture://'."`; row `error|` same text; 3 docs kept)
- [x] `POST /api/feeds/9999/refresh`: 404 `{"detail":"Feed not found"}`. (QA: `404` `{"detail":"Feed not found"}`)
- [x] A feed set to `removed` in the DB: refresh returns 409 `{"detail":"Feed was removed"}`. (QA: `409` `{"detail":"Feed was removed"}`)
- [x] A feed with a malformed URL (`http://exa%00mple.com/` stored raw with a NUL, or a 70-char host label):
  refresh returns 502, not 500. (QA: both `502`, errors `InvalidURL: ... '\x00' at position 10` and
  `UnicodeEncodeError: ... label too long`)
- [x] `/openapi.json` lists the refresh endpoint with the `RefreshResponse` schema. (QA: responses 200, 404, 409,
  502, 422; schema fields error, feed_id, new, status, updated)
- [ ] Live murat refresh against the real feed: needs you (network; the walkthrough covers it). (needs you: live
  external feed; covered by walkthrough steps 1-2; no screenshot, API only)

**QA fix** (after /qa 44a5d2a). feedparser sanitizes HTML by default, so `content_raw_html` lost the source's
`<script>`/`onclick`, which made it no different from `content_html`. Red: a new service test expecting
`<script>` in the raw column failed. Fix: `feedparser.parse(..., sanitize_html=False)`; nh3 in `content.py` stays
the only sanitizer. Green.
