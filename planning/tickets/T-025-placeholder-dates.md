---
id: T-025
title: "Treat year-1 placeholder dates as undated"
milestone: M3
status: in-progress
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
