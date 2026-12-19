---
id: T-018
title: "OPML import: add feeds from another reader's export"
milestone: M3
status: todo
blocked_by: [T-012]
---

## Scope
- Import an OPML file (feed-reader subscription export): add each `<outline xmlUrl=...>` through T-012's add
  flow, report per-feed results (added, already followed, failed).
- Parse the XML safely (untrusted upload).

## Carried over
- From T-013: feeds are managed from the Feeds sidebar (add) and each feed's page (remove); T-013 declined a
  separate "manage feeds" table. If an import makes the sidebar long, revisit that table here.
- From T-012: split out of T-012's optional scope. Adding fetches each feed one after another (30s timeout), so a
  large import is slow until T-019 parallelizes fetching.
- From T-017 (via T-009): link-out stubs in a feed with no channel `<link>` all get a hash key, so stubs with the same
  title and date collapse. No followed feed hits this; imported feeds might.
