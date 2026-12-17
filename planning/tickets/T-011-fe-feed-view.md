---
id: T-011
title: "FE: article list + article page"
milestone: M2
status: todo
blocked_by: [T-010]
---

## Scope
- Aggregated article list (title, feed, date, excerpt)
- Article page rendering sanitized content (readable typography, code blocks, images)
- Refresh button calling ingestion endpoint
- Desktop-first layout

## Notes
This is the POC — use it to pressure-test Q-01 and Q-07 before building more UI.

## Carried over
- From T-009 (`/qa` run): `stack.sh up` can't start the QA frontend while the user's `make dev-fe` runs: Vite's
  per-project lock (`vite:command-lock`) refuses a second dev server. Fix `stack.sh` (e.g. `--bypass-lock`) before
  this ticket's UI checks.
- From T-010: `GET /api/documents` pages by `limit`/`offset`; pages shift if a refresh adds documents between
  loads (shortcut noted in `DocumentRepo.list_newest`). Reset to the first page after a refresh, or move to a
  keyset cursor if that isn't enough.
