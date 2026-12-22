---
id: T-027
title: "Article state: triage, done, opened (backend)"
milestone: M6
status: done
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

## Plan
Backend only; nothing user-visible in the UI until T-028/T-029. Visible through the API (`/docs`, `curl`).

1. **Columns and migration.** `models/document.py`: `Triage` StrEnum (`new` | `saved` | `dismissed`),
   `triage` (`str_enum`, not null, `server_default="new"`), `triaged_at`, `done_at`, `opened_at` (`UTCDateTime`,
   nullable). Alembic migration (autogenerate, then hand-check the batch op and server default). No index: the
   table is ~1.3k rows. Tests: upgrading a DB with existing documents leaves them `new` with null timestamps
   (`tests/migrations`); a document inserted by ingestion is `new`; re-ingesting an edited entry of a saved, done
   article keeps its `triage`, `triaged_at`, `done_at`, `opened_at`.
2. **State moves in `DocumentService`.** One method per action, each loading the document (404 if missing),
   checking the move, setting columns with `utcnow()`, and committing:
   save (new → saved), dismiss (new | saved → dismissed), unsave (saved → new), undismiss (dismissed → new).
   A move not in that table raises `InvalidMoveError` (repeating a move, e.g. save on a saved article, is
   disallowed too). `triaged_at` is the time of the last move into saved/dismissed and is cleared on the way back
   to new, so it is null exactly when `triage` is `new`. `done` / `undone` set or clear `done_at` in any triage
   state and leave triage alone; repeating them is a no-op that keeps the first `done_at`. `opened` sets
   `opened_at` only when null; repeats are no-ops. Removed feeds' documents can still be moved (they open by id).
   Tests (`tests/services/test_document_service.py`, real temp DB): each allowed move and its timestamps; each
   disallowed move raises and changes nothing; done on a dismissed article keeps it dismissed; done twice keeps
   the first `done_at`; opened twice keeps the first `opened_at`; unknown id raises not-found.
3. **Action endpoints.** `api/routers/documents.py`: `POST /api/documents/{id}/{action}` for `save`, `dismiss`,
   `unsave`, `undismiss`, `done`, `undone`, `opened` (one route each, so `/docs` lists them). 200 with the updated
   `DocumentSummary`; 404 unknown id; 409 `ErrorDetail` "Can't <action> a <triage> article" on a disallowed move.
   `DocumentSummary` (so list items and the detail) gains `triage`, `triaged_at`, `done_at`; `opened_at` stays
   internal ("never shown"). Tests (`tests/api/test_documents_api.py`): one per status code; the GET detail
   doesn't change `opened_at`.
4. **List filters and sorts.** `GET /api/documents` gains `triage=<new|saved|dismissed>`, `done=<bool>`,
   `scored=<bool>` (`priority` not null), and `sort=triaged` (newest `triaged_at` first) and `sort=done` (newest
   `done_at` first), ties broken by the newest sort. Filters apply to `total` too: `_filtered` in
   `repos/document.py` takes them, so `list_page` and `count` can't drift. Tests (repo + API): Suggestions query
   (`triage=new&done=false&scored=true&sort=priority`) excludes saved, dismissed, done and unscored articles; Queue
   (`triage=saved&done=false&sort=triaged`) and Done (`done=true&sort=done`) order and filter; `total` matches each
   filter; unfiltered list unchanged (done and dismissed articles still show in Feeds).
5. **API types and docs.** `make gen-api`; `docs/architecture.md` data model moves the state columns into a
   "Built in M6 (T-027)" section and the endpoints into API conventions. `make check` green.

Resolves nothing in `Q-`/`D-`; Q-01/Q-03/Q-07 are already settled in views-and-states.md.

### Open points
1. **Action endpoint shape** (from the ticket): one `POST /api/documents/{id}/{action}` per move, or `PATCH` with
   the target state? Response body: the updated article summary, or 204?
   **Recommend:** one POST per action with the names in step 3 (`undismiss` and `undone` for the reverse moves),
   returning the updated `DocumentSummary` so T-028 can patch its cached rows without a refetch. The moves are the
   state machine, and a 409 names the disallowed move.
   *Settled 2026-12-21: as recommended.*

No architecture exceptions needed.

*Go-ahead 2026-12-21*

## Build log
- **Step 1** Columns and migration (`ad21eb47c7fb`). Red: `test_existing_documents_become_new_with_no_state_timestamps`
  (no such column: triage), `test_ingested_documents_start_untriaged` and
  `test_updating_an_edited_entry_keeps_its_article_state` (Document has no attribute `triage`). Green after the
  columns and migration; autogenerate output needed only formatting.
- **Step 2** State moves. Red: 16 new service tests failed on a `NotImplementedError` stub of `act`. Deviations:
  one `act(document_id, DocumentAction)` method with a move table, instead of one method per action (same
  behavior, less repetition). `DocumentService` now takes `(session, topics)` and builds its repos, like
  `FeedService`, because it now commits.
- **Step 3** Action endpoints. Red: 4 of the 5 new API tests failed with 404 (no route yet). The missing-document
  test passed before the route existed, by accident; it's kept for the 404 contract. Deviation: one route with
  an enum path parameter `{action}` instead of seven routes. `/docs` still lists the actions, and an unknown
  action is a 422.
- **Step 4** List filters and sorts. Red: the API view test (all 6 returned for Suggestions), the unknown-triage
  422 test, and the repo filter test (`list_page` had no `triage`). The state-sort repo test passed before the
  sorts were wired, by accident: the fixture's dates matched newest order. It passes for the right reason now.
  Filters go through `_filtered`, shared by `list_page` and `count`.
- **Step 5** `make gen-api`; the MSW fixtures in `frontend/src/test/handlers.ts` gained the three new required
  fields. `docs/architecture.md`: Article state moved from "Sketched" to the data model, and filters, sorts and
  the action endpoint were added to API conventions. `make check` green (269 backend, 121 frontend).

## Review
`/multi-review` of PR #26 (bugs, ponytail, spec, frontend). Nothing to fix before merge.
- Fixed: the last `else` in `DocumentService.act` treated any unhandled action as `opened`. It's now a `match`
  with an explicit `OPENED` case and `assert_never`, so pyright flags a new action with no case. _[bugs, ponytail]_
- Fixed: added a guard comment that repeating a triage move is deliberately a 409, and limited the router
  docstring's "repeats change nothing" to done/undone/opened. _[spec]_
- Carried to T-028: the action response has no `top_topic`, so merge it into cached rows rather than replace
  them. _[ponytail]_
- Carried to T-029: `ListSort` widened to include `triaged` and `done` after the regen. _[frontend]_
- Follow-up: the docstring fix changed the OpenAPI description, and CI's stale-schema check failed because I didn't
  re-run `make gen-api`. Fixed in 144f638.
- Dropped: "a plain string `'done'` falls through to opened". `act` is typed `DocumentAction`, the route passes
  enum members, and the `match` makes the point moot.

## Lessons
- Two tests passed before their code existed (the 404 for an unknown document, the state-sort order). A red run
  per test, not per step, would have caught that the sort fixture's dates matched the default order. Next time,
  give sort fixtures dates that disagree with newest order.
- A dispatcher over an enum should end in `assert_never` from the start. Two reviewers independently flagged the
  catch-all `else`.
- Any router edit, docstrings included, changes the OpenAPI schema. Run `make gen-api` after every backend API
  change, review fixes too. `make check` doesn't catch a stale `schema.d.ts`; only CI does.
- A walkthrough for a branch with a migration should start with `make migrate`: the worktree's DB was migrated at
  `worktree-init`, before the migration existed, so the first `make dev` failed with "no such column".
- Make ticket worktrees through T3 (as the worktree-per-ticket rule says), not `git worktree add`: T3's viewer showed
  this worktree's ticket read-only, so the user couldn't tick the walkthrough boxes.
- The workflow worked as planned for a backend-only ticket. Regenerating the API types broke the MSW fixtures,
  which `make check` caught. That's expected, but the plan could have listed `handlers.ts` under step 5.

## Manual QA
Backend only: try it through the API from this worktree (`make dev`, then the `/docs` URL it prints).

### Walkthrough
1. [x] Open `/docs` and expand `POST /api/documents/{document_id}/{action}`. Expected: the action dropdown lists
   save, dismiss, unsave, undismiss, done, undone and opened, and the 404, 409 and 422 responses are documented.
2. [x] `GET /api/documents?limit=1` and note an article id. Expected: the item has `"triage": "new"`,
   `"triaged_at": null` and `"done_at": null`.
3. [x] `POST /api/documents/<id>/save`. Expected: 200, `triage` is `saved` and `triaged_at` is set.
   `GET /api/documents?triage=saved&done=false&sort=triaged` (the Queue) lists it first.
4. [x] `POST /api/documents/<id>/save` again. Expected: 409 `{"detail": "Can't save a saved article"}`.
5. [x] `POST /api/documents/<id>/done`, then `GET /api/documents?done=true&sort=done`. Expected: it's listed
   (still `saved`), and it's gone from the Queue query in step 3.
6. [x] Undo: `POST .../undone`, then `POST .../unsave`. Expected: back to `new` with `triaged_at` and `done_at`
   null.

### /qa checks
/qa run 2026-12-22 at 334e53c: all 9 passed (evidence below).
/qa run 2026-12-22 at 144f638: all 9 passed again with the same results (re-run after regenerating a stale `schema.d.ts`, a docstring-only change).
1. [x] Migration on seeded data: `make seed-fixtures` into a migrated DB, then `GET /api/documents`. Expected:
   every item has `triage: "new"` and null `triaged_at` and `done_at`, and `total` matches the unfiltered count. (QA: 11 fixture docs, total 11, triage {new}, triaged_at and done_at all null)
2. [x] Unknown article: `POST /api/documents/999999/save`. Expected: 404 `{"detail": "Document not found"}`. (QA: 404 `{'detail': 'Document not found'}`)
3. [x] Unknown action: `POST /api/documents/<id>/archive`. Expected: 422. (QA: 422)
4. [x] Disallowed move: dismiss an article, then `save` it. Expected: 409
   `{"detail": "Can't save a dismissed article"}`, and `GET` shows it still dismissed. (QA: dismiss 200, save 409 `Can't save a dismissed article`, GET triage dismissed)
5. [x] Done is independent: `done` on a dismissed article. Expected: 200 with `triage` still `dismissed`.
   Posting `done` again returns the same `done_at`. (QA: 200 dismissed 2026-12-22T13:46:04.066705Z, again same done_at)
6. [x] Opened is internal: `POST .../opened`. Expected: 200, and neither the response nor
   `GET /api/documents/<id>` contains `opened_at`. The column is set in the DB (`sqlite3`), and a second POST
   keeps the first time. (QA: 200, opened_at in neither response nor detail; DB 13:46:04.071222, unchanged after a 2nd POST 1.1 s later. Doc 9, opened in the UI via GET, kept a null opened_at)
7. [x] Filters and totals: with one saved, one dismissed and one done article, `total` for `triage=new`,
   `triage=saved`, `triage=dismissed`, `done=true` and `done=false` each equals its item count, and
   new + saved + dismissed adds up to the unfiltered total. `scored=true` on the unscored fixtures is 0 items,
   `total` 0. (QA: all 11/11, new 9/9, saved 1/1, dismissed 1/1, done=true 1/1, done=false 10/10, scored=true 0/0; 9+1+1 = 11)
8. [x] Bad filter values: `triage=archived`, `done=maybe` and `sort=random` each return 422. (QA: 422, 422, 422)
9. [x] Frontend unaffected: the Feeds page loads the article list and an article opens, with no console errors. (QA: 11 rows; clicking "Best of metadata in 2026" opened /articles/9 with that h1; console clean; screens/9-list.png, 9-article.png)

Explainer: ~/explainers/2026-12-22-T-027-article-state-api.html at 144f638
