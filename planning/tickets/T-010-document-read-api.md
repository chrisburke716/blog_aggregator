---
id: T-010
title: "Document read: repo + service + API"
milestone: M2
status: in-progress
blocked_by: []
---

## Scope
- `GET /documents` (paginated, newest first, optional `feed_id` filter)
- `GET /documents/{id}` (full content)
- Response schemas designed for list vs detail (list excludes full content)

## Carried over
- From T-008: exclude documents whose feed is `removed` (they stay in the DB but are hidden from the list and
  the feed filter). Documents of `candidate` feeds and documents with no feed are not excluded by this rule.
  (Saved/rated ones from removed feeds will show in the library later.)

## Plan
Backend only; nothing in the UI changes (T-011 uses this). User-visible only through the API (`/docs`, `curl`).

1. **Repo reads** (`repos/document.py`): `list(feed_id, limit, offset)` and `count(feed_id)`, both skipping
   documents whose feed is `removed`; existing `get(id)` reused for detail. Tests (`tests/repos/`):
   - the list is newest first by `published_at`; a document with no `published_at` sorts by its `created_at`
     (see open point 1); ties break by `id` descending, so pages are stable
   - documents of a `removed` feed are not listed or counted; documents of `candidate` feeds and with no feed are
   - `feed_id` keeps only that feed's documents; `feed_id` of a removed feed gives an empty list and count 0
   - `limit`/`offset` page through the list without gaps or repeats
   - listing doesn't load the deferred content columns (the list stays cheap)
2. **Service** (new `services/document.py`, `DocumentService`): `list_documents(feed_id, limit, offset)`
   returning the page and the total; `get_document(id)` raising `DocumentNotFoundError` when missing. Read-only,
   so no commit. Tests (`tests/services/`): a missing id raises; a document of a removed feed is still returned
   by id (open point 3); the list returns the page plus the total across pages.
3. **API** (new `api/routers/documents.py`, `api/schemas/document.py`, `get_document_service` in `deps.py`,
   registered in `main.py`):
   - `GET /api/documents?feed_id=&limit=&offset=` → `DocumentPage {items: [DocumentSummary], total}` (open
     point 2). `limit` default 50, 1–200; `offset` ≥ 0 (FastAPI validates, 422 otherwise).
   - `DocumentSummary`: `id, feed_id, feed_title, title, url, author, published_at, excerpt, word_count,
     content_status`. No content columns.
   - `GET /api/documents/{id}` → `DocumentDetail`: the summary fields plus `content_html` (the sanitized HTML;
     raw HTML and plain text stay internal: one is unsafe to render, the other is for the LLM). 404 when missing.
   Tests (`tests/api/`): list returns 200 with `items` and `total` and no content fields; bad `limit` → 422;
   detail returns `content_html`; unknown id → 404.
   Then `make gen-api` and commit `schema.d.ts`.
4. **Docs**: architecture.md "API conventions" gets the page envelope and the removed-feed rule.

Resolves nothing in `Q-`/`D-`; Q-07 lean ("single aggregated list with feed filter") is what this serves.

### Open points
1. **Order of documents with no `published_at`.** Some feeds omit dates. Options: (a) sort them by when we
   first stored them (`created_at`) mixed in with the rest; (b) put them all last; (c) all first.
   **Recommend (a):** a dateless post shows up where it arrived, which is roughly when it was published.
   *Settled 2026-12-17: (a), order by `coalesce(published_at, created_at)` desc, then `id` desc.*
2. **List response shape** (public API, T-011 builds on it). Options: (a) envelope `{items, total}`;
   (b) bare array. **Recommend (a):** the FE can show "N articles" and know when to stop paging, and adding
   fields later (cursor) doesn't break clients.
   *Settled 2026-12-17: (a) `{items, total}`.*
3. **Detail of a document whose feed is `removed`.** Options: (a) still return it by id; (b) 404 like the list
   hides it. **Recommend (a):** the T-008 rule hides them from the list and filter only, and saved/rated ones
   must open from the library later; an old link keeps working.
   *Settled 2026-12-17: (a) detail returns it; only the list and filter hide removed feeds.*

No architecture exceptions needed.

*Go-ahead 2026-12-17*

## Build log
**Step 1** (repo). Red: the 5 new tests in `tests/repos/test_document_repo.py` failed with `AttributeError: 'DocumentRepo' has no attribute 'list_visible'`. Added `list_visible`/`count_visible` sharing one filter (outer join to feed, `status IS NOT 'removed'`, so feedless documents stay). The "body columns unloaded" test guards the existing `deferred` columns and passes with any list query.
**Step 2** (service). Red: with an empty `DocumentService` skeleton (methods raising `NotImplementedError`), the 3 tests in `tests/services/test_document_service.py` failed. `DocumentService` takes the repo (like `HealthService`) and returns a `DocumentPage(items, total)`; read-only, no commit.
**Step 3** (API). Red: 4 of 5 tests in `tests/api/test_documents_api.py` failed with 404 (no route); the unknown-id 404 test passed early, as expected. Added `api/schemas/document.py` (`DocumentSummary`, `DocumentDetail`, `DocumentPage`), `api/routers/documents.py`, `get_document_service`, router registration, and `make gen-api`. `feed_title` comes from the `feed` relationship via `AliasPath`; the repo list now uses `contains_eager(Document.feed)` on its existing join so listing a page doesn't lazy-load each feed. Added a test beyond the plan: a feedless document lists with `feed_id`/`feed_title` null.
Deviation: architecture.md says repos hold no business rules, so the repo methods became `list_newest`/`count` with a keyword-only `exclude_feed_status`, and `DocumentService` owns "hide removed feeds" (`HIDDEN = FeedStatus.REMOVED`). Added a service test that the list hides removed feeds' documents. This is a refactor of already-green code, so there was no red run.
**Step 4** (docs). architecture.md "API conventions" now gives the `{items, total}` page, the ordering, the removed-feed rule and the detail fields. `make check` green.

## Review
`/multi-review` (bugs, ponytail, spec; no frontend changes). No fix-before-merge findings; ponytail and spec reported none.

Fixed (worth considering):
- Offset pages shift when ingestion adds documents between loads: `# shortcut:` comment in `DocumentRepo.list_newest`, carried to T-011.
- The detail test now asserts `feed_title` (the detail endpoint loads the feed by a different path than the list's `contains_eager`).
- Renamed the service's `DocumentPage` to `DocumentList` so it no longer shares a name with the API schema.

Dropped:
- A future `published_at` pins a post to the top: that is the agreed order (open point 1), and the reviewer had low confidence.
- No index on `coalesce(published_at, created_at)`: one user and a small table. Revisit if the list gets slow.
- Detail runs 3 queries with a possible `DetachedInstanceError`: the request session is open during serialization, and 3 queries for one document is fine.

### Lessons
- The "no business rules in repos" rule only came up after step 3 and needed a refactor. Next time, when planning a repo method, ask where the filtering rule lives.
- The bugs reviewer's naming-clash and missing-assert findings were cheap catches. The plan's test list could include "detail returns the same summary fields as the list".

## Manual QA
API only; no UI changes.

### Walkthrough
- [ ] With `make dev` running and the murat feed seeded and refreshed (`curl -X POST localhost:8000/api/feeds/1/refresh`), open `http://localhost:8000/docs` and run `GET /api/documents`. Expected: `{items, total}` with the newest post first, each item showing `feed_title`, `title`, `published_at`, `excerpt` and no content fields.
- [ ] Copy an `id` and run `GET /api/documents/{id}`. Expected: the same fields plus `content_html`, the post's readable HTML.
- [ ] Run `GET /api/documents?limit=2&offset=2`. Expected: the 3rd and 4th items of the full list, and the same `total`.

### /qa checks
/qa run 2026-12-17 at 70a37be:
- [x] `GET /api/documents` on the fixture DB returns 200 with `total` equal to the number of fixture documents and items ordered by `published_at` descending. Expected: no `content_html`, `content_raw_html` or `content_text` keys. (QA: 200; total 6 = 6 fixture documents, `published_at` strictly descending (2026-12-09 … 2024-03-29), no content keys)
- [x] `GET /api/documents?feed_id=<each fixture feed>` returns only that feed's documents, and `total` matches. Expected: the totals add up to the unfiltered total. (QA: feed 1 → 3 items all feed 1 ("Hamel's Blog"), feed 2 → 3 items all feed 2 ("Metadata"); 3+3 = 6)
- [x] `GET /api/documents?feed_id=9999` returns 200 with `{items: [], total: 0}`. (QA: 200 `{"items":[],"total":0}`)
- [x] `limit=0`, `limit=201`, `offset=-1` and `limit=abc` each return 422. (QA: 422, 422, 422, 422)
- [x] `GET /api/documents/9999` returns 404 with `{"detail": "Document not found"}`. (QA: 404 `{"detail":"Document not found"}`)
- [x] Detail of a fixture document returns `content_html` with no `<script>` tags or `on*=` attributes. (QA: docs 1 and 4: `content_html` 117 / 8321 chars, no `<script>`, no `on*=` attributes; keys are the summary fields + `content_html` only)
- [x] After setting a fixture feed to `removed` in the QA DB (`sqlite3 ... "update feed set status='removed' where id=1"`), its documents leave the list and `total` drops; `feed_id=1` gives an empty list; detail of one of its documents still returns 200. (QA: after `status='removed'` on feed 1: total 3, items all feed 2; `feed_id=1` → `{"items":[],"total":0}`; `GET /documents/1` → 200)
- [x] `/docs` and `/openapi.json` show both endpoints with the `DocumentPage` and `DocumentDetail` schemas. (QA: `/docs` 200; openapi has `/api/documents`, `/api/documents/{document_id}` and `DocumentPage`, `DocumentSummary`, `DocumentDetail`)

Explainer: ~/explainers/2026-12-17-T-010-document-read-api.html at 0ecf276
