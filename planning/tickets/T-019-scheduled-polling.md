---
id: T-019
title: "Scheduled polling + parallel refresh"
milestone: M3
status: done
blocked_by: []
---

## Scope
- Poll active feeds on a schedule (Q-08 put scheduling in M3), replacing the fixed `STALE_AFTER` startup
  catch-up interval.
- Refresh feeds in parallel on the thread pool (architecture.md) instead of one after another.

## Carried over
- From T-011 (via T-012): `POST /api/feeds/refresh` refreshes active feeds one after another inside the request
  (30s timeout each; `# shortcut:` in `services/ingestion.py`).
- From T-017: Blogger backfill (`POST /api/feeds/{id}/backfill`) is started by hand only. Run unfinished
  backfills (`backfill_state.done` not set) automatically, outside the normal refresh.
- From T-018: `POST /api/feeds/import` adds feeds one after another inside the request (each a discovery fetch
  plus a refresh, 30s timeout each; `# shortcut:` in `services/feed.py`). Parallelize it with the same pool.
- From T-017: extraction of new teaser stubs fetches each article page inside the refresh (30s timeout each).

## Plan

Backend only; nothing new in the UI. User-visible: new articles appear without pressing Refresh (the article
list already refetches on window focus), Blogger feeds load their older posts on their own, and Refresh and
OPML import get faster (bounded by the slowest feed instead of the sum). Resolves the Q-08 follow-up
("scheduling in M3").

**Why the writes change first.** Today one process-wide `_refresh_lock` serializes every refresh, so a pool
would gain nothing. It also guards against SQLite: a refresh autoflushes its first insert and then holds the
write lock while it fetches stub article pages (up to 30s each), so a second parallel writer would hit
`busy_timeout` (5s) and fail with "database is locked". So: a refresh does all its network work with no SQL
writes pending, and writes only at commit; the global lock becomes a per-feed lock.

1. **Writes only at commit, per-feed lock** (`services/ingestion.py`).
   `_refresh`/`backfill_by_id` run under `session.no_autoflush`; `_store` remembers the documents it added this
   batch by dedupe key (so a key repeated inside one feed still updates instead of inserting twice).
   `_refresh_lock` becomes a lock per feed id.
   Tests (behaviors):
   - a feed with the same entry twice stores one document (keeps today's behavior without autoflush).
   - while one feed's refresh is stuck in a slow article-page fetch, another feed's refresh in another
     thread completes and commits (fake client that blocks on an `Event` for one URL; fails today on the
     global lock).
   - two refreshes of the same feed in parallel threads store each document once (the race the lock exists for).
2. **Parallel refresh on a thread pool** (`services/ingestion.py`, `api/deps.py`).
   A module function `refresh_feeds(session_factory, client, feed_ids)` runs `refresh_by_id` for each feed in a
   `ThreadPoolExecutor` (8 workers, module constant), one session per worker, results in the input order, an
   unexpected exception in one feed becomes that feed's `error` result (as `_refresh_each` does now).
   `refresh_all` and `refresh_stale` use it; `IngestionService` gets the session factory from a new
   `get_session_factory` dep. `POST /api/feeds/refresh` keeps its shape: still answers when every feed is done.
   Tests:
   - refresh-all with two feeds whose fetches each wait for the other to start finishes (proves they overlap;
     deadlocks, with a timeout, if sequential).
   - one feed raising an unexpected error still returns OK results for the others, in feed order.
   - the existing refresh-all API tests pass unchanged.
3. **Parallel OPML import** (`services/feed.py`, `api/deps.py`).
   `import_opml` runs `_import_one` per URL on the same pool, each in its own session/`FeedService`, rows in
   file order. Two outlines resolving to one feed URL in parallel (homepage + feed URL) would collide on the
   unique `feed_url`: on `IntegrityError`, roll back and add again once, which finds the feed (`already_following`).
   Tests:
   - import of two feeds overlaps their fetches (same overlap fake as step 2).
   - a homepage and its feed URL in one file give one feed, one `added` and one `already_following` row.
   - the existing import tests pass unchanged (order, failures, re-follow).
4. **Poller replaces the startup catch-up** (`services/ingestion.py`, `main.py`, `config.py`, `.env.example`).
   A daemon thread `poll_feeds(session_factory, client, interval, stop)`: every tick (5 min, module constant)
   it refreshes active feeds not fetched within `interval` (via step 2), then runs unfinished backfills
   (step 5), then `stop.wait(tick)`. The first tick runs at startup, which is the old catch-up; ticking more
   often than the interval bounds staleness to interval + 5 min and recovers soon after the laptop wakes.
   Settings: `BLOG_AGG_REFRESH_ON_STARTUP` becomes `BLOG_AGG_POLL_FEEDS` (bool, default true; off in tests and
   the `/qa` stack) and `BLOG_AGG_POLL_INTERVAL_MINUTES` (default 60). `STALE_AFTER` goes. Shutdown sets `stop`;
   the client is closed only if the poller thread has stopped (as now with the startup thread).
   Tests:
   - with polling on, a stale feed is fetched once at startup and a fresh one isn't.
   - a feed goes stale and is fetched on a later tick (tick shortened in the test).
   - with polling off, nothing is fetched.
   - setting `stop` ends the thread.
5. **Automatic Blogger backfill** (`services/ingestion.py`, `repos/feed.py` if a query is cleaner).
   Each tick, after the refresh, every active feed with `adapter == blogger` and `backfill_state.done` unset
   gets `backfill_by_id`, on the pool; a failed page is logged and retried on a later tick (the cursor already
   resumes there). The manual endpoint stays.
   Tests:
   - a tick backfills an unfinished Blogger feed to the end; a finished one and a generic one fetch no pages.
   - a failing page leaves earlier pages stored and the next tick resumes at it.
6. **Docs and cleanup.** `docs/architecture.md` (Scheduling, "Now" paragraph, backfill, importing, the lock),
   `CLAUDE.md` if commands change, `.claude/skills/qa/stack.sh` (env var rename), remove the three T-019
   `# shortcut:` comments. Stub extraction stays sequential inside one feed: a slow page now holds only its own
   feed's worker, so it keeps a `# shortcut:` and no carry-over. Verification: `make check`.

### Open points

1. **Scheduler: APScheduler or a plain thread loop?** `architecture.md` says "APScheduler interval job".
   - APScheduler: new dependency; we'd use one interval job, no cron, no job store.
   - A daemon thread with `Event.wait(tick)`: ~15 lines, stdlib, same behavior, easy to test.
   **Recommend:** the thread loop. We need one fixed job; the dependency buys nothing yet. Changes the
   architecture doc (decision-log row).
   *Settled 2026-12-18: thread loop.*
2. **Poll interval: env setting only, or in the UI?**
   **Recommend:** env only (`BLOG_AGG_POLL_INTERVAL_MINUTES`, default 60). Single user; a settings page is not
   in any ticket.
   *Settled 2026-12-18: env only.*
3. **When automatic backfill runs.** Options: every 5-min tick for any unfinished Blogger feed (a newly added
   one starts within 5 min; a page that keeps failing is retried every 5 min, one request to one host); or only
   when the feed's hourly refresh is due (a new feed waits up to an hour, failures retried hourly).
   **Recommend:** every tick. Failing backfill pages have been rare (murat: 6 pages, none failed) and the cost of
   a retry is one request.
   *Settled 2026-12-18: every tick.*
4. **Refresh and import stay synchronous.** The Refresh button and OPML import still wait for every feed
   (now in parallel), so the UI keeps showing per-feed results. The alternative (return at once, run in the
   background) needs polling or a status endpoint in the UI.
   **Recommend:** stay synchronous; revisit if a big import is still too slow.
   *Settled 2026-12-18: synchronous.*

No other architecture exceptions: layers, sync code, services owning commits and real-SQLite tests all hold.

*Go-ahead 2026-12-18*

## Build log

**Step 1** (writes only at commit, per-feed lock). Red: `test_a_slow_feed_does_not_hold_up_another_feeds_refresh`
failed (the fast feed's refresh never finished while the slow one sat in an article fetch: global lock). The
repeated-entry and same-feed-in-parallel tests passed before the change, as intended: they guard the behavior
the change could break. `DocumentRepo.add` no longer flushes (an explicit flush would take the write lock
despite `no_autoflush`); nothing used the id before commit. Added a `session_factory` fixture to `conftest.py`.

**Step 2** (parallel refresh). Red: `test_refresh_all_fetches_feeds_in_parallel` failed (feeds fetched one after
another broke the barrier, both `error`). Deviation: no `get_session_factory` dep and no `refresh_feeds`
module function. A helper `services/parallel.py::map_in_sessions(session, items, work)` opens worker sessions on the
calling session's engine, so `IngestionService`, `FeedService` and `SeedService` keep their constructors and
steps 3 and 5 reuse it. `test_refresh_all_reports_an_unexpected_failure_and_continues` now patches the class (workers
build their own service) and checks the failed feed's title is still readable after its session closed;
`test_refresh_stale_...` expires the test session before asserting (the writes happen in worker sessions).

**Step 3** (parallel OPML import). Red: `test_import_adds_feeds_in_parallel` failed (sequential adds broke the
barrier). The homepage + feed URL test passed while the import ran sequentially. Once the import ran in parallel
it failed with `IntegrityError: UNIQUE constraint failed: feed.feed_url` (the test holds both inserts until both
lookups are done), and `FeedService.add` now rolls back and calls itself again on that error. Ran the threaded
tests 20 times: no flakes. `test_import_reports_each_feed_in_file_order` compares feed ids instead of object
identity (rows now carry worker-session objects).

**Step 4** (poller replaces the startup catch-up). Red: `tests/services/test_polling.py` failed at collection
(`poll_feeds` didn't exist). Built with step 5 in one pass, since both live in `poll_feeds`. Deviation: no separate
"stop ends the thread" test; `test_polling_runs_again_each_tick_until_stopped` covers it. `test_startup_refresh.py`
became `test_polling_app.py`; the startup test now checks only the first fetch, because murat is a Blogger feed and
the poller backfills it next. `poll_interval_minutes` must be > 0.

**Step 5** (automatic Blogger backfill). Red: same collection failure as step 4. `IngestionService.backfill_unfinished`
filters `list_active()` in Python (adapter and `backfill_state.done`), so `repos/feed.py` didn't change. A failed page
is logged and retried on the next tick (`test_a_failed_backfill_page_is_retried_on_the_next_tick`).

**Step 6** (docs and cleanup). `docs/architecture.md`: Scheduling, Manual refresh and Concurrency replace the "Now
(T-009)" paragraph; backfill and import updated. `.env.example` and `.claude/skills/qa/stack.sh` use
`BLOG_AGG_POLL_FEEDS`. All three T-019 `# shortcut:` comments are gone. `make check` green.

## Review

`/multi-review` on PR #16 (bugs, ponytail, spec; frontend skipped, no frontend changes). Each fix was written
test-first, and every new test failed before its fix. The threaded tests ran 20 times with no flakes.

**Fixed**
- Connection pool: file SQLite engines kept SQLAlchemy's default cap of 5 + 10 connections. Pool workers hold a
  connection through network waits, so a poll overlapping Refresh all could wait 30s and then fail. Now
  `max_overflow=-1` (`tests/test_db.py`). _[bugs]_
- Shutdown hang: Python joins thread-pool workers at exit after they drain the queue, so stopping the server
  waited for a whole tick, multi-page backfills included. `map_in_sessions` takes `stop` and skips items not yet
  started (`StoppedError`, which ends the poller); `backfill_by_id` checks `stop` between pages. _[ponytail]_
- `FeedService.add` called itself with no limit on `IntegrityError`. It now retries only if the feed row exists,
  and otherwise re-raises. _[bugs, ponytail, spec]_
- An unexpected refresh error rolled back `last_fetched_at`, so the poller fetched the feed every 5 min. `refresh()`
  now catches it, rolls back and records `error` / "unexpected error" like a fetch error. `_refresh_one` lost its
  try, together with the `session.refresh` that could itself raise and fail all of Refresh all. A single
  `POST /feeds/{id}/refresh` that hits an unexpected error is now a 502 with "unexpected error", not a 500.
  _[ponytail, bugs]_
- Guard comment on `DocumentRepo.add` (no flush). _[spec]_
- A backfill took the feed lock for its whole run. It now takes it per page, after the fetch, and skips a page a
  parallel backfill already stored. _[bugs]_
- A backfill now stops when its feed is removed. _[bugs]_
- Restored the `# shortcut:` for article pages fetched one after another within one feed, which plan step 6
  promised. _[spec]_

**Dropped**
- A long backfill delays later refreshes in that tick: it happens once per feed and takes minutes at most.
- A page that keeps failing is retried every tick: settled at the plan gate (open point 3).
- `defaultdict` lock creation is unsafe without the GIL: we run standard CPython.
- `get_one` outside the try in `_refresh_one`: it fails only if the DB itself fails (feeds are never deleted).

### Carried over / follow-ups
- Q-13 (backfill cutoff) is still open; since this ticket the poller backfills full histories automatically, noted on Q-13 in the tracker.

### Lessons
- The plan named the SQLite write lock but not the connection pool cap or Python's executor join at exit. A plan
  that adds threads should check pool sizes and shutdown, not only locks.
- "Set `stop` before calling = run one tick" was a test shortcut, and the real shutdown fix broke it. Test
  helpers shouldn't depend on edge semantics that production code may change.
- The spec reviewer caught a `# shortcut:` that the plan promised and the build dropped. The build log should
  tick off each promise in a plan step, not only its tests.

## Manual QA
Nothing new on screen. What changes is when and how fast feeds load. The walkthrough uses your real
`data/app.db` (many feeds since the T-018 import) and the network. The `/qa` checks run offline against a
local server that serves the fixture feeds with a delay, with a second API that has polling on.

### Walkthrough
*Skipped by the user 2026-12-19: hard to see on real data (no new articles to refresh, murat's backfill was already done); revisit if issues show up in use. The /qa checks cover the same behavior offline.*
- [ ] Start `make dev` and watch its log. Within a few seconds of startup it prints `feed N: ok, …` lines for
      every feed not fetched in the last hour, several at once (the order is mixed, not 1, 2, 3, …). Then
      `feed N backfill: …` lines for Blogger feeds whose backfill isn't finished.
- [ ] Start `make dev-fe`, open http://localhost:5173, and click **Refresh**. It finishes in about the time of
      the slowest feed (seconds), not the sum of all feeds, and shows results per feed as before.
- [ ] Open Metadata (murat). If its backfill hadn't been run before, its article list now goes back years
      without your pressing anything.
- [ ] Leave the app open for more than an hour (or set `BLOG_AGG_POLL_INTERVAL_MINUTES=1` in `backend/.env`
      and restart). Feeds refresh on their own: new `feed N: ok` log lines every interval, rounded up to a
      5-minute tick.
- [ ] Press Ctrl-C on `make dev` while it is refreshing. It exits within a few seconds (at worst one feed
      timeout, 30s), and doesn't wait for every remaining feed.

### /qa checks
/qa run 2026-12-19 at c34c1ce: all 7 pass. Offline: a local server served fixture feeds with a delay; polling
checks ran on extra APIs (:8101, :8102) against copies of the QA DB.
- [x] Refresh all with 6 feeds whose server waits 2s per request (`POST /api/feeds/refresh`): 200 in under 5s
      (it would take 12s one after another), 6 `ok` rows in feed id order. (QA: HTTP 200 in 2.05s; rows `[(1, ok), (2, ok), (3, ok), (4, ok), (5, ok), (6, ok)]`)
- [x] Refresh with the UI's **Refresh** button on the same 6 slow feeds: it completes, the articles appear,
      no console errors. (QA: Refreshing… then done in 2.4s, "No new articles" notice, 6 feeds and their articles listed, console empty; `/var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa/screens/2-refresh-button.png`)
- [x] OPML import of 4 slow feeds plus a homepage whose `<link rel="alternate">` points at one of them: 200 in
      under 6s, rows in file order, that feed gets one `added` and one `already_following` row with the same
      feed id, 4 feeds in total. (QA: HTTP 200 in 4.10s; feed10 `added` id 8, feed11 `added` 7, home.html `already_following` 8, feed12 `added` 10, feed13 `added` 9; feed count 6 → 10)
- [x] A second API on :8101 with `BLOG_AGG_POLL_FEEDS=true`, on a DB where every feed's `last_fetched_at` was
      set to two hours ago: within 10s of startup every active feed has a fresh `last_fetched_at` and the log
      has one `feed N: ok` line per feed. A paused feed is not fetched. (QA: 8s after start, all 10 active feeds had `last_fetched_at` 05:01:21–23 (was 03:01) and 10 `feed N: ok` log lines; paused feed 2 kept 03:01:11, and the server log shows no request for its URL)
- [x] On that API, a Blogger fixture feed (murat) with an unfinished backfill is continued by the first tick:
      `backfill_state.done` becomes true and the log has a `feed N backfill:` line. The manual
      `POST /api/feeds/{id}/backfill` still answers 200 afterwards (nothing left to fetch). (QA: feed 11 `backfill_state` `{}` → `{"next_start": 4, "done": true}`, log `feed 11 backfill: 0 new, 0 updated`, server got `?start-index=1&max-results=150`; manual backfill → 200 `{"feed_id":11,"new":0,"updated":0}`)
- [x] SIGINT to the polling API while its first tick has 20 stale feeds whose server waits 5s each (8 in flight,
      12 queued): the process exits within 8s, and the 12 queued feeds were never fetched (server log). (QA: 8 requests in flight at SIGINT; exited after 4.7s; the server log still had 8 requests 6s later)
- [x] `BLOG_AGG_REFRESH_ON_STARTUP=true` left in the environment: the API starts normally (the old name is ignored). (QA: the polling API on :8101 was started with it set; health 200 and polling ran)

The only change after the /qa sha is deleting `PR_DESCRIPTION.md`, which the review commit added by mistake (7a4da6f).
No code changed.

Explainer: ~/explainers/2026-12-19-T-019-scheduled-polling.html at 7a4da6f
