# T-019: Scheduled polling + parallel refresh

## Why
Feeds were only refreshed at startup or on Refresh, one after another, so one dead feed (30s timeout) made Refresh and OPML import slow, and Blogger archives only loaded when backfill was called by hand. This adds a background poller and runs per-feed work on a thread pool. A pool alone would have gained nothing, though: a process-wide lock serialized every refresh, and SQLite allows one writer.

## Key decisions
**A refresh writes nothing until its commit.** It runs under `no_autoflush`, and `DocumentRepo.add` no longer flushes. Before this, a refresh's first insert took SQLite's write lock and kept it while article pages downloaded (up to 30s each), so a second writer running at the same time would fail after `busy_timeout` (5s). Documents added in the same batch are tracked by dedupe key, so an entry repeated within one feed still updates instead of inserting twice.
**A lock per feed replaces the global lock.** Two refreshes or backfills of the same feed still can't race on the `(feed_id, dedupe_key)` insert, and different feeds run side by side (`test_a_slow_feed_does_not_hold_up_another_feeds_refresh`).
**`map_in_sessions` opens worker sessions on the caller's engine.** This avoids passing a session factory through deps, `FeedService` and `SeedService`. Refresh all, the poller's refreshes and backfills, and OPML import all use it (8 workers, results in input order).
**The poller is a daemon thread, not APScheduler** (settled at the plan gate). It ticks every 5 min, with the first tick at startup. Each tick refreshes active feeds older than `BLOG_AGG_POLL_INTERVAL_MINUTES` (default 60), then continues unfinished Blogger backfills. Ticking more often than the interval means a laptop waking from sleep catches up within 5 min.
**Refresh and import stay synchronous.** Their responses are unchanged, so there is no API or frontend change. They just finish when the slowest feed does, instead of after every feed in turn.
**A parallel import of a homepage and its feed URL adds one feed.** Both resolve to the same `feed_url`. The add that loses the insert gets an `IntegrityError`, rolls back and runs `add` again, which finds the feed (`already_following`). A test holds both inserts until both lookups are done, so the race happens every run.

## Cross-cutting
- `BLOG_AGG_REFRESH_ON_STARTUP` is replaced by `BLOG_AGG_POLL_FEEDS` (also in `.env.example` and the `/qa` stack). A local `.env` that sets the old name is now ignored.
- `docs/architecture.md`: Scheduling, Manual refresh and Concurrency sections; backfill and import updated.

## Out of scope
Article-page extraction inside one feed stays sequential (a slow page now holds up only its own feed's worker). There is no UI for the poll interval (env only).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
