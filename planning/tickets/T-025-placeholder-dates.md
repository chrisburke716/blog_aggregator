---
id: T-025
title: "Treat year-1 placeholder dates as undated"
milestone: M3
status: done
blocked_by: []
---

## Scope
- Hugo feeds send `<pubDate>Mon, 01 Jan 0001 00:00:00 +0000</pubDate>` for pages that have no date (Lil'Log's
  FAQ). Parse any year-1 `published_at` (and `source_updated_at`) as `None` in the generic adapter (`_utc` in
  `ingestion/adapters/generic.py`), with a fixture test.
- Fix rows already stored: refresh only rewrites a document when `source_updated_at` changes, so existing
  year-1 dates won't correct themselves. Needs a data migration (set year-1 dates to NULL).

## Notes for planning
- Undated documents sort by `created_at` (T-010), so the FAQ page will move from the bottom of the list to
  where it was first fetched (near the top today). Decide in the plan whether that's acceptable or undated
  documents should sort last.
- Undated documents count as before the Q-13 LLM cutoff: no automatic LLM processing.
- Dedupe keys only use the date when an entry has no guid; check that a changed date can't create a duplicate.

## Plan
Backend only. User-visible: Lil'Log's FAQ page shows no date (the list already renders `null` as blank) and
moves from the bottom of "All articles" to wherever its `created_at` puts it. No API or schema change.

1. **Parse year-1 as undated** (`ingestion/adapters/generic.py` `_utc`). `_utc` returns `None` for year 1, so
   both `published_at` and `source_updated_at` get it. Tests (`tests/ingestion/test_generic_adapter.py`, inline
   RSS like the existing tests):
   - an entry with `pubDate` `Mon, 01 Jan 0001 00:00:00 +0000` parses with `published_at` `None`;
   - a year-1 `updated` (Atom) parses with `source_updated_at` `None`;
   - a normal date in the same feed still parses (guards against over-matching).
   Every feed (Blogger included) is parsed by the generic adapter, so this covers all of them.
2. **Data migration** (`alembic/versions/<rev>_clear_year_1_dates.py`, data only, like the T-017 one):
   `UPDATE document SET published_at = NULL WHERE published_at < '0002-01-01'`, same for `source_updated_at`.
   SQLite stores `UTCDateTime` as text (`'0001-01-01 00:00:00.000000'`), so the string compare is exact.
   Downgrade: no-op (the placeholder carried no information). Test (`tests/migrations/test_migrations.py`):
   upgrading from the previous head turns a year-1 `published_at`/`source_updated_at` into NULL and leaves a
   real date untouched.
3. **Verify** `make check`, then `make migrate` on `data/app.db` and confirm the FAQ row (id 1231) is NULL.

Checked, no change needed:
- Dedupe: the date only enters the key in the hash fallback (no usable guid *and* the link equals the site
  URL). The FAQ has a guid and its own link, so its key doesn't move and no duplicate appears.
- Refresh won't re-break the row: the parser now yields `None`, and the row is only rewritten when
  `source_updated_at` changes.
- Q-13: undated counts as before the LLM cutoff (already in architecture.md); nothing to build here.

### Open points
1. **Where should undated documents sort?** Today undated falls back to `created_at` (T-010), which puts the FAQ
   near the top of "All articles" until newer posts push it down. Options: (a) keep the `created_at` fallback;
   (b) sort undated last (changes T-010's ordering for every undated row, including future ones).
   **Recommend: (a).** It's one page, it sinks as new posts arrive, and stubs or feeds that omit dates
   genuinely are "new when we first saw them". Revisit only if undated pages become common.
   *Settled 2026-12-19: (a). Undated documents keep the `created_at` fallback; no ordering change.*

No architecture exceptions needed.

*Go-ahead 2026-12-19*

## Build log
**Step 1** Red: both new adapter tests failed with `datetime(1, 1, 1, tzinfo=UTC) is not None` (year-1
`pubDate` and Atom `updated`). `_utc` now returns `None` for `tm_year == 1`; ingestion tests green.

**Step 2** Red: the migration test kept `'0001-01-01 00:00:00.000000'` after upgrading to head (no migration
yet). Added data-only revision `31cd80d5b3f1`; migration tests green.

**Step 3** `make check` green (193 backend, 81 frontend). `make migrate` on `data/app.db` (backed up first):
row 1231 (Lil'Log FAQ) now has `published_at` and `source_updated_at` NULL; no year-1 dates remain.
No deviations from the plan.

## Review
`/multi-review` on PR #20 (bugs, ponytail, spec; no frontend changes).

Fixed:
- **Placeholder with a positive offset got through** (bugs, ponytail). feedparser reads
  `Mon, 01 Jan 0001 00:00:00 +0100` as year 100 (`+1400` as year 1400), so `tm_year == 1` and the migration's
  `< '0002-01-01'` both missed it. Both now use a pre-1900 floor, with an adapter test for `+0100` and a
  year-100 row in the migration test. Deviation from the plan's `'0002-01-01'`; same intent (placeholder =
  undated), and no blog post predates 1900.
- **Stray T-020 tracker edit** (bugs, spec). My own setup `sed` matched T-020's row (`| M3 | todo | — |`)
  before T-025's. Reverted to `todo`.

Dropped:
- **Changed date could re-key a hash-fallback document and duplicate it** (bugs, ponytail). Real in principle
  (`dedupe.py` hashes `published_at` when guid and link both equal the site URL), but the only year-1 row in
  `data/app.db` was the FAQ, keyed by its guid; none of the 7 `sha256:` rows had a pre-1900 date. Nothing to
  re-key.

### Lessons
- Never `sed` a tracker row by its status cells; anchor on the ticket id. Two rows looked identical.
- Plan-time dedupe check was right for the data but should have also run feedparser on offset variants of
  the placeholder: the parser, not the feed, decides what year arrives.
- `/qa`'s `stack.sh` has fixed ports and a fixed `QA_DIR`, so two tickets running `/qa` in parallel worktrees
  collide (T-020's stack held :8100). This run used its own ports by hand; `stack.sh` should take a port offset
  or derive ports and `QA_DIR` from the worktree.
  Carried to T-026.

## Manual QA
Only real data has a year-1 date (Lil'Log's FAQ); the fixture feeds don't. `data/app.db` is already migrated;
a pre-migration copy is at
`/private/tmp/claude-503/-Users-chris-Projects-blog-aggregator/6ce937b7-9c0c-4c24-9529-9c327f767bfd/scratchpad/app-before-t025.db`.

### Walkthrough
- [x] `make dev` + `make dev-fe`, open "All articles" and scroll to the very bottom: the last article is a real
  2007 murat post, no longer "FAQ".
- [x] Open the Lil'Log feed page in the sidebar: "FAQ" appears with no date next to it, among the posts fetched
  at the same time as it (today that is the top of the Lil'Log list).
- [x] Open "FAQ": the article view renders with no date, no "0001".

### /qa checks
/qa run 2026-12-19 at 37418b5: own stack on :8200/:5373 (the T-020 session's /qa stack held :8100), DB = migrated copy of the pre-T-025 backup.
- [x] On a copy of the pre-migration backup, `alembic upgrade head` clears row 1231's `published_at` and
  `source_updated_at`, and the count of non-NULL dates otherwise stays the same (no real date touched). (QA: before 1315 `published_at` / 899 `source_updated_at` non-NULL, row 1231 `'0001-01-01 …'`,NULL; after upgrade `53a0348f1ae1 -> 31cd80d5b3f1`: 1314 / 899, row 1231 NULL,NULL)
- [x] With the API on that migrated copy, `GET /api/documents?page_size=1000` has the FAQ with
  `published_at: null`, and no item has a date starting `0001`. (QA: page size caps at 200, so paged `limit`/`offset` over all 1315: FAQ id 1231 `published_at: null`, zero `0001` dates)
- [x] The last item of `GET /api/documents` (oldest) is not the FAQ. (QA: last is id 912 "I am sorry officer…" 2007-08-03; FAQ is 5th overall, between 2026-12-19 and 2026-12-18 posts)
- [x] Refresh the Lil'Log feed (`POST /api/feeds/<id>/refresh` or the refresh button) against the live feed:
  FAQ's `published_at` stays null and no second FAQ row appears. (needs you: hits the live feed, which the QA stack never fetches; after `make dev` polls, `sqlite3 data/app.db "select id, published_at from document where title='FAQ'"` should show one row, NULL; user confirmed 2026-12-19)
- [x] UI on the migrated copy: the FAQ row in the Lil'Log list shows a blank date, no layout gap or "Invalid
  Date"; no console errors. (QA: Lil'Log list row reads "FAQ / Lil'Log / Q: How can I…" with no "·" or date, other rows "Lil'Log · Jul 3, 2026"; article view has no 0001/Invalid Date; console only vite debug + DevTools hint; /private/tmp/claude-503/-Users-chris-Projects-blog-aggregator/6ce937b7-9c0c-4c24-9529-9c327f767bfd/scratchpad/qa/screens/5-faq-list.png, 5-faq-article.png)

Explainer: ~/explainers/2026-12-19-T-025-placeholder-dates.html at 679053b
