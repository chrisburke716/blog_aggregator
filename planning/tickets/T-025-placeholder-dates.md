---
id: T-025
title: "Treat year-1 placeholder dates as undated"
milestone: M3
status: todo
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
