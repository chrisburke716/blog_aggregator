---
id: T-027
title: "Article state: triage, done, opened (backend)"
milestone: M6
status: todo
blocked_by: []
---

## Goal
Store what I've decided about each article (saved, dismissed, done, opened) so the Suggestions, Feeds and Library
views can be filters over one list endpoint. States and allowed moves: [views-and-states.md](../views-and-states.md).

## Scope
- Columns on `document` (settled 2026-12-21, see below): `triage` enum (`new` | `saved` | `dismissed`,
  server default `new`), `triaged_at`, `done_at`, `opened_at`. Migration adds them; existing articles become `new`.
- A service that enforces the triage moves: save (new → saved), dismiss (new | saved → dismissed), unsave
  (saved → new), undo dismiss (dismissed → new). A disallowed move is a 409. Done and undone set or clear
  `done_at` in any triage state. Opened sets `opened_at` the first time only.
- Endpoints for each action, including `POST /api/documents/{id}/opened` (settled 2026-12-21: explicit POST, the
  article GET stays read-only).
- `GET /api/documents` gains `triage=` and `done=` filters, `scored=` (if Suggestions shows scored articles only,
  T-028), and sorts for the Library tabs (newest saved, newest done). List items and the detail carry `triage`,
  `done_at`.

## Settled before planning (2026-12-21)
- **State lives on `document`, not a `document_state` table.** State is one-per-article and the app is single
  user; the column default covers every insert path (ingestion, backfill, M7's feedless documents), so no path can
  forget to create a state row. A separate table pays off only with several users or a state history. Ingestion
  only inserts documents today; anything that later updates them must leave these columns alone.
- **Opened is recorded by an explicit POST from the article page**, not as a side effect of
  `GET /api/documents/{id}`: preloading, `/qa` or scripts can't fake an open, and the read path never takes
  SQLite's write lock.

## Out of scope
- UI (T-028, T-029). User ratings (M8). Follow feed (M7, Q-02). Search `?q=`.

## Open points (settle in /plan-ticket)
- **Action endpoint shape**: one `POST /api/documents/{id}/{action}` per move, or `PATCH` with the target state?
  Recommend one POST per action: the moves are the state machine, and a 409 names the disallowed move.
