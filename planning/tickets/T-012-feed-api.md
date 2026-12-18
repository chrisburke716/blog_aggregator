---
id: T-012
title: "Feed service + API: add / list / remove"
milestone: M3
status: in-progress
blocked_by: [T-009]
---

## Scope
- `POST /feeds` with URL; discover feed URL from a site URL if given a homepage
- Validate by fetching once; trigger initial ingestion
- `GET /feeds`, `DELETE /feeds/{id}` (decide: keep or delete its documents?)
- ~~Optional: OPML import~~ moved to T-018

## Carried over
- From T-008: "remove feed" is a soft delete (`status=removed`, stops polling, articles kept); never
  hard-delete a feed (`document.feed_id` is `ON DELETE RESTRICT`). Adding a URL that matches a removed feed
  flips that row back to `active`, and its old articles reappear.
- From T-011: `POST /api/feeds/refresh` refreshes active feeds one after another inside the request (30s timeout
  each; `# shortcut:` in `services/ingestion.py`). Move to the thread pool (or a background job) once feeds grow.

## Plan
User-visible: API only (`/docs`, `curl`); the UI for it is T-013. `make gen-api` regenerates the frontend schema.

Decided here (one clear answer, not open points):
- One new `FeedService` (`services/feed.py`) owns add / list / remove; routers call it only. Initial ingestion
  reuses `IngestionService.refresh(feed)` (lock, error storage, commit all included).
  `# shortcut:` adding fetches the feed twice (validate, then refresh); fine for one user adding by hand.
- Discovery: when the fetched URL doesn't parse as a feed, read `<link rel="alternate">` tags of type
  `application/rss+xml` / `application/atom+xml` from the HTML (stdlib `html.parser`, relative hrefs resolved),
  take the first one, fetch and parse it. No probing of common paths (`/feed`, `/rss.xml`): `# shortcut:`, add
  if a real site needs it.
- URLs are matched exactly (after pydantic `HttpUrl` normalization), no http/https or trailing-slash folding.
- Errors: 422 for a non-http(s) URL (pydantic) and for "no feed found at this URL"; 502 when fetching fails
  (as refresh does). `DELETE` is a soft delete (T-008): 204, idempotent on an already removed feed, 404 unknown.
- Adapter detection at add time stays with T-017 (added to its Carried over); new feeds get `generic`.

1. **Discovery helper** (`ingestion/discovery.py`, `tests/ingestion/test_discovery.py`). Tests: finds RSS and
   Atom alternate links in document order; resolves a relative href against the page URL; ignores other `rel`s
   and non-feed types (e.g. `text/html` alternates, stylesheets); a page with none gives an empty list.
2. **FeedService + repo** (`services/feed.py`, `repos/feed.py` `list_followed`,
   `tests/services/test_feed_service.py`, fake client over `httpx.MockTransport`). Tests:
   - adding a feed URL creates an `active` feed with its title and ingests its articles;
   - adding a homepage URL discovers the feed link and stores the feed URL, not the homepage;
   - a page that is neither a feed nor links one raises and creates nothing;
   - a fetch failure raises and creates nothing;
   - re-adding per open point 1 (existing active feed, removed feed whose old articles reappear in the article
     list, and a homepage whose discovered feed URL already exists);
   - removing a feed sets `removed`, keeps its articles, and stops it from being refreshed by `refresh_all`;
     removing an unknown id raises;
   - the list follows open point 2.
3. **API** (`api/routers/feeds.py`, `api/schemas/feed.py` `FeedCreate` / `FeedResponse`, `api/deps.py`,
   `tests/api/test_feeds_api.py`, `frontend/src/api/schema.d.ts` via `make gen-api`). `FeedResponse`: id,
   feed_url, site_url, title, status, last_fetched_at, last_fetch_status, last_fetch_error. Tests:
   `POST /api/feeds` returns 201 and the feed (200 for an existing one per open point 1); 422 for `ftp://...`
   and for a page with no feed; 502 on a fetch failure; `GET /api/feeds` returns the list; `DELETE` returns 204,
   204 again, 404 for an unknown id.
4. **Docs** (`docs/architecture.md` ingestion "Now" and feed API, `services/seed.py` docstring, T-017 Carried
   over, decision log). Verification: `make check`.

### Open points
1. **Adding a URL that is already a feed.** T-008 settled that a `removed` feed flips back to `active` with its
   old articles. Open: an existing `active` one, and `paused` / `candidate` ones.
   - (a) Idempotent: return the existing feed with 200 (no refetch if active); `removed`, `paused` and
     `candidate` flip to `active` and get refreshed. New feeds get 201.
   - (b) 409 "already following" for `active`; flips as in (a) for the rest.
   **Recommend: (a).** Adding twice isn't an error for one user; T-013 can still say "already following" from
   the 200 vs 201. Adding is the explicit "poll this" ask, so a paused or candidate feed becomes active.
   *Settled 2026-12-17: (a).* Adding twice isn't an error; 201 new, 200 existing.
2. **What `GET /api/feeds` lists.**
   - (a) The feeds I follow: everything except `removed` and `candidate` (candidates are M7 suggestions).
   - (b) Everything, with status, and the UI filters.
   **Recommend: (a)**, matching how T-010 hides removed feeds' articles; M7 can add a candidates view.
   *Settled 2026-12-17: (a).* The list shows the feeds I follow, so it matches the article list (paused fixture
   feeds included). Where candidates show (here and in the article list) is M7's call.
3. **OPML import** (optional in Scope).
   - (a) Defer to a new M3 ticket. (b) Drop it. (c) Do it here.
   **Recommend: (a).** Separate parsing and bulk-add error reporting; not needed to add feeds by hand.
   *Settled 2026-12-17: (a).* Moved to T-018.
4. **T-011 carry-over: sequential `refresh_all`.** More feeds make Refresh slower (30s timeout per dead feed).
   - (a) Keep the shortcut; carry it to a new M3 ticket for scheduled polling + parallel refresh (Q-08 put
     scheduling in M3, and no ticket holds it yet).
   - (b) Move refresh to the thread pool here.
   **Recommend: (a).** Out of this ticket's scope, and the scheduler changes how refresh runs anyway.
   *Settled 2026-12-17: (a).* Moved to T-019.

No architecture exceptions needed. `blocked_by` T-009 is done.

*Go-ahead 2026-12-17*

## Build log
- **Step 1** Discovery helper (`ingestion/discovery.py`, stdlib `HTMLParser`). Red: all 5 tests in
  `test_discovery.py` failed on the `NotImplementedError` stub. Added a case-insensitive `rel`/`type` test
  (real pages vary in case). Green.
- **Step 2** `FeedService` (add / list_followed / remove) and `FeedRepo.list_excluding`. Red: the 14 service
  tests and the repo test failed on `NotImplementedError` stubs. Added two cases beyond the plan: a discovered
  link that isn't a feed creates nothing, and an active feed re-added isn't fetched. Fetch failures surface as
  the service's `FeedUnreachableError` so the router doesn't import from `clients/`. Green.
- **Step 3** API: `GET /api/feeds`, `POST /api/feeds` (`FeedCreate.url: HttpUrl`), `DELETE /api/feeds/{id}`;
  `make gen-api`. Red: 7 of 8 new tests failed with 404 (no routes); "delete unknown is 404" passed early
  (any missing route is 404), it guards the real handler. Green; `make check` green.
- **Step 4** Docs: architecture.md (adding feeds, idempotent re-add, feeds API), seed docstring, T-017 carried
  over (adapter detection at add time). Deviation: `GET /api/feeds` is an unpaginated list, an exception to
  "list endpoints are paginated" in architecture.md, recorded there; flagged at the QA gate. `make check` green.

## Review
`/multi-review` (bugs, ponytail, spec, frontend). Fixed, test-first (red: 5 new tests failed, then green):
- Relative feed links resolved against the URL as typed, not the page after redirects: `FetchResult.url` now
  carries the final URL and discovery resolves against it. _[bugs]_
- Discovered feed URLs stored raw: now normalized with pydantic `HttpUrl` like typed ones, so they match an
  existing feed; non-http(s) links (`feed://`) count as "no feed found" (422), not 502. _[bugs, ponytail, spec]_
- Discovery tried only the first `<link>`: now tries each in order. _[bugs]_
- 422/404/502 bodies were untyped in the OpenAPI schema (our 422 override hid FastAPI's): an `ErrorDetail`
  model (`detail: str | list`) on the new endpoints' error responses; `make gen-api`. _[frontend, bugs, ponytail]_

Dropped:
- Double-submit race → IntegrityError 500 _[bugs, ponytail]_: `add` looks the URL up again after the fetch, so
  no I/O sits between lookup and insert; a test (another session commits the feed during the fetch) guards it.
- Unexpected error in the first refresh leaves a saved feed with a 500 _[bugs]_: `refresh` already records fetch
  and parse errors; anything else is a bug that 500s the same way on every endpoint.
- Re-adding an active feed whose last fetch failed doesn't refetch _[spec]_: settled behavior (open point 1);
  the Refresh button covers it, and T-013 shows `last_fetch_error`.
- Empty, malformed feed treated as "no feed" _[bugs]_: refresh rejects the same feed, so adding it would only
  store an erroring feed.
- `<base href>` ignored in discovery _[bugs]_: rare; the redirect fix covers the common case.
- Missing adapter-detection comment _[spec]_: the `shortcut:` in `services/ingestion.py` already names T-017.
- Untyped error bodies on older endpoints (refresh, documents) _[frontend, pre-existing]_: out of scope.

### Lessons
- Discovery deserved a "redirected homepage" case in the plan: the fake transport didn't follow redirects, so
  the tests couldn't see the bug. Fakes should mirror the real client's settings (`follow_redirects=True`).
- Overriding a status in FastAPI `responses=` replaces its schema; give every declared error a `model`.

## Manual QA
API only (no UI until T-013). Run against `make dev` (:8000); `/docs` shows the three endpoints.

### Walkthrough
Walkthrough done by the user 2026-12-18.
- [x] `curl -s localhost:8000/api/feeds` → a JSON list with the murat feed (after `make seed`), `status: "active"`.
- [x] Add a real blog by its homepage: `curl -s -i -X POST localhost:8000/api/feeds -H 'content-type: application/json'
      -d '{"url":"https://hamel.dev/"}'` → `201`, `feed_url` is the site's feed (not the homepage), a `title`,
      `last_fetch_status: "ok"`; its articles appear on the home page at :5173.
- [x] Run the same POST again → `200`, the same `id`.
- [x] `curl -s -i -X DELETE localhost:8000/api/feeds/<id>` → `204`; the feed is gone from `GET /api/feeds` and
      its articles from the home page.
- [x] POST it again → `200`, `status: "active"`, and the articles are back.

### /qa checks
/qa run 2026-12-17 at 7868af2:
Local "blog": `python3 -m http.server 8765` in a temp dir holding `feed.xml` (a fixture feed) and `index.html`
(`<link rel="alternate" type="application/atom+xml" href="feed.xml">`), plus `redirect` → `/index.html` where
the check needs one.
- [x] POST a direct feed URL (`http://localhost:8765/feed.xml`) → 201, `title` set, `last_fetch_status: "ok"`;
      `GET /api/documents` shows its articles. (QA: 201, `title: "Metadata"`, `last_fetch_status: "ok"`; `/api/documents` total 3, all feed 1)
- [x] POST the homepage `http://localhost:8765/` → 200 with the same feed (discovered URL matches). (QA: 200, `id: 1`, `feed_url` `.../feed.xml`)
- [x] POST a page with no feed link → 422 `{"detail": "No feed found at ..."}`. (QA: 422 `{"detail":"No feed found at http://127.0.0.1:8765/nofeed/"}`)
- [x] POST `ftp://example.com/x` → 422 with a validation-list `detail`. (QA: 422, `detail` list with `type: url_scheme`)
- [x] POST `http://localhost:8799/` (nothing listening) → 502 `{"detail": "Could not fetch ...: ..."}`, quickly. (QA: 502 `{"detail":"Could not fetch http://127.0.0.1:8799/: ConnectError: [Errno 61] Connection refused"}` in 8 ms)
- [x] DELETE the feed → 204; again → 204; `DELETE /api/feeds/99999` → 404 `{"detail": "Feed not found"}`. (QA: 204, 204, 404 `{"detail":"Feed not found"}`)
- [x] After DELETE: `GET /api/feeds` omits it, `GET /api/documents` omits its articles, `POST /api/feeds/refresh`
      doesn't list it, `GET /api/documents/<one of its ids>` still 200. (QA: feeds `[]`, documents total 0, refresh `[]`, document by id 200)
- [x] With `make seed-fixtures`: `GET /api/feeds` includes the paused fixture feeds, ordered by id. (QA: `[(2, paused, Hamel's Blog), (3, paused, Metadata)]`)
- [x] `/docs` and `/openapi.json`: the three endpoints, `FeedCreate`, `FeedResponse`, `ErrorDetail` on 404/422/502. (QA: paths list/add/remove present; POST 201/200/422/502, DELETE 204/404; 502 and 404 reference `ErrorDetail`; `/docs` 200)
- [x] `api.log` has no tracebacks after the run. (QA: 0 tracebacks in `api.log`)

Explainer: ~/explainers/2026-12-17-T-012-feeds-api.html at 7a0ca24
