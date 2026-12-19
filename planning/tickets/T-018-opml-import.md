---
id: T-018
title: "OPML import: add feeds from another reader's export"
milestone: M3
status: done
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

## Carried over: outcome
- "Manage feeds" table: not built. The user imported their full export from another reader and raised
  nothing; T-013's decision stands.
- Hash-key stub collapse: no change. Not checked against the user's imported feeds; a real feed that hits it gets
  its own ticket.
- Sequential fetching: carried to T-019.

## Plan
User-visible: an "Import OPML" button in the Feeds sidebar, under "Add feed", and `POST /api/feeds/import` (`/docs`,
`curl`). `make gen-api` regenerates the frontend schema.

Decided here (one clear answer, not open points):
- **Upload as JSON, not multipart.** `POST /api/feeds/import` takes `{"opml": "<file text>"}` (`max_length`
  1,000,000 chars); the browser reads the file with `File.text()`. FastAPI's `UploadFile` needs the
  `python-multipart` dependency for nothing a string field can't do, and a JSON body stays typed in `schema.d.ts`.
- **Safe parsing with the stdlib.** `xml.etree.ElementTree` on Python 3.14 (bundled expat 2.11) refuses entity
  expansion bombs and never fetches external entities (expat >= 2.4.1; Python docs, "XML vulnerabilities"), so no `defusedxml`.
  Not lxml (installed via trafilatura): its parser resolves entities by default. The size cap bounds the rest.
- **What counts as a feed:** every `<outline>` with an `xmlUrl` attribute, at any depth (folders/categories are
  flattened; we have no folders). URLs are stripped and de-duplicated in file order. A non-http(s) `xmlUrl` is a
  `failed` row ("Not an http(s) URL"), not a parse error.
- **Not OPML** (malformed XML, root isn't `<opml>`, or no `<outline xmlUrl>` at all) → 422 before anything is
  added.
- **Per-feed outcome comes from `FeedService.add`.** `add` returns `(feed, AddOutcome)` with
  `CREATED / REFOLLOWED / ALREADY_FOLLOWING` instead of `(feed, is_new)`; the router keeps 201 for `CREATED`, 200
  otherwise (no API change). Import maps `CREATED`/`REFOLLOWED` → `added`, `ALREADY_FOLLOWING` →
  `already_following`, `NoFeedFoundError` / `FeedUnreachableError` → `failed` with the message.
- **Each feed commits on its own** (as `add` already does), so one failure or a dropped request keeps the feeds
  added before it. Import is in `FeedService.import_opml`; parsing is a pure function in `ingestion/opml.py`
  (no DB, like `discovery.py`).
- Carried over, not acted on: the long-sidebar "manage feeds" table (revisit only if the user asks after
  importing; nothing here needs it) and the T-017 hash-key stub collapse (no change; a real imported feed that
  hits it gets its own ticket).

Steps:
1. **OPML parser** (`ingestion/opml.py`: `feed_urls(text) -> list[str]`, raises `OpmlParseError`; fixtures in
   `tests/fixtures/opml/`). Tests (`tests/ingestion/test_opml.py`):
   - a flat OPML returns its `xmlUrl`s in file order;
   - outlines nested in folders are found, folder outlines without `xmlUrl` are skipped;
   - duplicate and whitespace-padded URLs come back once, stripped;
   - malformed XML, a non-`<opml>` root and an OPML with no feeds each raise `OpmlParseError`;
   - an entity-expansion ("billion laughs") document raises `OpmlParseError` instead of expanding;
   - an external entity (`<!ENTITY x SYSTEM "file:///etc/passwd">`) is never read into a URL.
2. **`FeedService.add` outcome + `import_opml`** (`services/feed.py`, `api/routers/feeds.py` for the tuple change).
   Tests (`tests/services/test_feed_service.py`, existing add tests updated to the outcome):
   - add reports `CREATED`, `REFOLLOWED` (removed/paused feed) and `ALREADY_FOLLOWING` (active feed);
   - importing an OPML of a new feed, an already followed one, a removed one and an unreachable one reports
     `added`, `already_following`, `added`, `failed` (with the fetch error) in file order, and the removed one is
     active again;
   - a feed that fails doesn't stop the ones after it, and the feeds before it stay saved;
   - an `ftp://` `xmlUrl` is a `failed` row and is never fetched;
   - not-OPML text raises and adds nothing.
3. **API** `POST /api/feeds/import` (`api/schemas/feed.py`: `OpmlImport`, `ImportResult` rows of
   `url`, `status`, `feed` (`FeedResponse | null`), `error`); `make gen-api`. Tests (`tests/api/test_feeds_api.py`):
   - 200 with one row per feed, statuses as above;
   - not-OPML text → 422 `{"detail": "..."}`;
   - a body over the size cap → 422.
4. **Frontend** `useImportOpml` (`api/feeds.ts`, invalidates feeds and documents), `ImportOpmlButton`
   (`features/feeds/`, under `AddFeedButton` in `FeedSidebar`): button → dialog with a file picker
   (`accept=".opml,.xml"`) and Import; while pending the dialog says it is importing and can't be closed; on
   success the dialog shows a summary ("3 added, 1 already following, 1 failed") and the failed rows with their
   errors; on a 422 it shows the API's message. MSW handler in `test/handlers.ts`. Tests
   (`ImportOpmlButton.test.tsx`):
   - choosing a file and importing shows the summary counts and each failed feed's URL and error;
   - the sidebar lists the newly added feeds after the import (invalidation);
   - a 422 shows the API's message and keeps the dialog open to pick another file;
   - Import is disabled until a file is chosen, and the dialog can't be closed while importing;
   - an import where every feed is already followed says so ("Nothing new: 4 already following").
5. **Verification**: `make check`; import a real export (fixture OPML of the two followed feeds plus one new) in
   the running app.

### Open points
1. **Slow imports.** Each feed is fetched (twice, T-012 shortcut) one after another with a 30s timeout, inside the
   request, until T-019. A 50-feed export can take minutes with a spinner.
   - (a) Synchronous in the request, as above; `# shortcut:` pointing at T-019. No progress, but the dialog says it
     may take a while, and partial results are saved if it dies.
   - (b) Background job + progress polling endpoint now.
   **Recommend: (a).** Single user, imports are rare, T-019 brings the thread pool; (b) adds a job table or
   in-memory job state for a one-off action.
   *Settled 2026-12-18: (a).* In the request, `# shortcut:` to T-019; the dialog warns it may take a while.
2. **Feeds I removed that are in the file.** Adding by hand re-follows a removed feed (T-012). An old export from
   another reader may still list feeds removed here on purpose.
   - (a) Re-follow them, like adding by hand (reported as `added`).
   - (b) Skip them, reported as `previously_removed`; re-add by hand if wanted.
   **Recommend: (a).** Importing is an explicit "follow these"; one rule for both add paths, and removing again is
   one click.
   *Settled 2026-12-18: (a).* Import re-follows removed feeds, reported as `added`.
3. **UI in this ticket?**
   - (a) Yes: the "Import OPML" button and results dialog (step 4).
   - (b) API only; UI later.
   **Recommend: (a).** It's a user feature and the file picker is small next to T-013's dialog.
   *Settled 2026-12-18: (a).* Button and results dialog are in this ticket.

No architecture exceptions needed. `blocked_by` T-012 is done.

*Go-ahead 2026-12-18*

## Build log
- **Step 1** OPML parser (`ingestion/opml.py`, stdlib ElementTree). Red: all 9 tests in `test_opml.py` failed on
  the `NotImplementedError` stub. One fixture file (a nested reader export) instead of a fixtures folder per case;
  the other cases are inline strings. Green.
- **Step 2** `FeedService.add` returns `(feed, AddOutcome)`; `import_opml` + `ImportRow`/`ImportStatus`; router maps
  `CREATED` → 201. Red: the 9 updated add tests failed on the old bool (`assert True is AddOutcome.CREATED`), the 5
  import tests on the `NotImplementedError` stub. Added a case beyond the plan: a homepage with no feed link is a
  `failed` row with the "No feed found" message. Green; full backend suite green.
- **Step 3** `POST /api/feeds/import` (`OpmlImport`, `ImportResult`); `make gen-api`. Red: the 3 new API tests got
  405 (no route). Green; backend suite and pyright green.
- **Step 4** `useImportOpml` (invalidates feeds and documents), `ImportOpmlButton` under "Add feed" in the sidebar,
  default MSW handler. Red: all 8 tests failed on "Unable to find role=button Import OPML". Two cases beyond the
  plan: a body over the size cap shows "The file is over 1 MB" (FastAPI's list-shaped 422), and the results stay
  shown while the dialog fades out, with a reopened dialog starting fresh. The mutation lives in the button, not
  the dialog, per the frontend skill. Green; `make check` green.
- **Step 5** Verification: `make check` green. Against a running API on a temp DB, importing
  `tests/fixtures/opml/reader_export.opml` (real murat and hamel feeds, a duplicate, one dead URL) took 1.9 s:
  murat and hamel `added` with titles, the duplicate collapsed, example.com `failed` with "HTTP 404". A second
  import reported both feeds `already_following`; `<x/>` gave 422 "Not an OPML file". The browser check is part of
  Manual QA.

## Review
`/multi-review` on PR #15 (bugs, ponytail, spec, frontend). Verdict: ready after one fix.

Fixed:
- **An unexpected error stopped the whole import** (all four reviewers, `services/feed.py` `_import_one`): only the
  two expected errors were caught, so e.g. an IntegrityError while storing a feed's articles gave a 500 with no
  rows and skipped the rest of the file. Now caught like `_refresh_each`: roll back, log, `failed` row "unexpected
  error". Test: a feed whose refresh raises is a failed row and the next feed is still added (red: `RuntimeError:
  boom`).
- **Sidebar stale after a failed import** (bugs, spec): `useImportOpml` invalidated on success only, but feeds commit
  one by one. Now `onSettled`. Test: a 500 after a feed was saved still shows it in the sidebar (red without the
  change).
- **Double submit and a silent read failure** (bugs, frontend): the form awaited `file.text()` before `mutate`, so
  Import stayed enabled during the read and a failed read showed nothing. The hook now takes the `File` and reads it
  inside the mutation, so pending and error cover the read. Test: an unreadable file shows its error.
- **Importing notice not announced** (frontend): `role="status"` on the dialog text. Test asserts the status role.
- **Router imported `OpmlParseError` from `ingestion/`** (bugs; CLAUDE.md layers): re-exported from `services/feed.py`.
- **Expat version** (spec): the plan said ">= 2.6", the docstring ">= 2.4.1" (the release that added the
  amplification limit). The plan now agrees.

Dropped:
- **Focus to Close when results appear** (frontend): `autoFocus` is refused by `jsx-a11y/no-autofocus`, and an
  effect for focus wasn't worth it. MUI's focus trap keeps focus inside the dialog.
- **A re-followed feed whose refresh fails is reported `added`** (bugs): same as adding it by hand (it stays active
  with `last_fetch_error` on its page). The user settled on "re-follow, reported as added".
- **Duplicates counted by raw string, not normalized URL** (bugs, nit): a second spelling of the same feed reports
  `already_following`, which is accurate.
- **The cap is 1,000,000 characters, not bytes** (bugs, nit): close enough for a guard against huge pastes.

### Lessons
- Plan the "unexpected error" case whenever a loop promises "one failure doesn't stop the rest". The repo already
  had the pattern (`_refresh_each`), and the plan only listed the expected errors.
- For a mutation whose server work commits as it goes, invalidate in `onSettled`. Worth a line in the frontend
  skill.
- Doing async work (reading a file) before `mutate` opens a window that `isPending` doesn't cover. Put it inside
  `mutationFn`.

## Manual QA
Run `make dev` + `make dev-fe` and open http://localhost:5173. Sample file:
`backend/tests/fixtures/opml/reader_export.opml` (murat and hamel, a duplicate murat, and a dead example.com URL).

### Walkthrough
- [x] In the Feeds sidebar, under "Add feed", click **Import OPML**. A dialog opens with an "OPML file" picker and
      Import disabled.
- [x] Choose `reader_export.opml` and click **Import**. The button says "Importing…", the text warns it can take a
      few minutes, and Cancel and Escape don't close it.
- [x] When it finishes, the dialog shows a summary such as "1 added, 1 already following, 1 failed" (depending on
      which feeds you already follow) and lists `https://example.com/feed.xml` with "Could not fetch …: HTTP 404".
- [x] Click **Close**. The sidebar now lists Metadata and Hamel's Blog, and their articles are in the list.
- [x] Import the same file again. It says "1 already following" plus the failure, or "Nothing new: 2 already
      following" if you remove the dead line first.

User walkthrough 2026-12-18: all steps pass. Also imported the OPML export from their usual reader into
`data/app.db` (many feeds); worked fine.

### /qa checks
/qa run 2026-12-18 at 39daf67: all 8 pass.
- [x] Import on a fresh DB with the sample file through the API (`POST /api/feeds/import` with
      `{"opml": "<file text>"}`; the real murat and hamel feeds need network): 200, rows in file order, murat and
      hamel `added` with a `feed`, the duplicate gone, example.com `failed` with "HTTP 404" and `feed: null`. (QA: HTTP 200; `added` murat (feed 1), `added` hamel (feed 2), `failed` example.com `feed: null` "Could not fetch https://example.com/feed.xml: HTTP 404"; 3 rows for 4 outlines)
- [x] Not OPML (`{"opml": "<html></html>"}`) → 422 `{"detail": "Not an OPML file"}`; malformed XML → 422 "Not
      valid XML: …"; an OPML with no `xmlUrl` → 422 "No feeds in the OPML file". Nothing is added in any of them. (QA: 422 `{"detail":"Not an OPML file"}`; 422 "Not valid XML: no element found: line 1, column 12"; 422 "No feeds in the OPML file"; feed count unchanged at 2)
- [x] A body of 1,000,001 characters → 422 with `string_too_long`. (QA: 422, `detail[0].type` `string_too_long`, loc `["body","opml"]`)
- [x] An OPML with `xmlUrl="ftp://example.com/feed"` → a `failed` row "Not an http(s) URL". (QA: 200 `[{"url":"ftp://example.com/feed","status":"failed","feed":null,"error":"Not an http(s) URL"}]`)
- [x] A removed feed in the file comes back: remove Metadata from its page, import the sample, and Metadata is
      `added` and back in the sidebar with its old articles. (QA: DELETE feed 1 → 204, list [2, 3]; import → murat `added`; feed 1 active again, 25 articles before and after; sidebar lists Metadata. `/var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa/screens/5-sidebar-refollowed.png`)
- [x] UI: picking a non-OPML file (any `.xml` that isn't OPML) shows "Not an OPML file" in the dialog, which stays
      open with Import enabled. (QA: an RSS file shows "Not an OPML file" in the dialog, Import enabled. `/var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa/screens/6-not-opml.png`)
- [x] UI layout: the Import OPML button matches the Add feed button's width and style; the results dialog wraps
      long failed URLs; no console errors during an import. (QA: both buttons 240 px wide at x=64, same outlined style; a 150-char failed URL wraps, no horizontal overflow in the 600 px dialog; the only console line is the browser logging the deliberate 422 of the previous check. `/var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa/screens/7-buttons.png`, `7-results.png`)
- [x] `POST /api/feeds` still returns 201 for a new feed and 200 for one already followed (the `AddOutcome` change). (QA: new simonwillison.net feed → 201; hamel already followed → 200)

Explainer: ~/explainers/2026-12-18-T-018-opml-import.html at f687269
