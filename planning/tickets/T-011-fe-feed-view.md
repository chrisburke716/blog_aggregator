---
id: T-011
title: "FE: article list + article page"
milestone: M2
status: done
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

## Plan
User-visible: the home page becomes the article list (with Refresh), and each article opens an in-app article
page. Backend: one new endpoint for "refresh all" (open point 1). Doesn't resolve Q-01/Q-07; it's the POC that
informs them (the feed filter from Q-07's lean is T-013).

1. **QA stack can run beside `make dev-fe`** (carried over from T-009). `.claude/skills/qa/stack.sh`: start the
   QA Vite with `--bypass-lock` (or the Vite 8 equivalent; check the flag exists first).
   Check: `stack.sh up` succeeds while a `make dev-fe` is running; `stack.sh down` leaves the user's one alone.
2. **Refresh-all endpoint** (open point 1). `services/ingestion.py` `refresh_all()` refreshes every `active`
   feed and returns their results; `api/routers/feed.py` `POST /api/feeds/refresh` returns
   `list[RefreshResponse]`, always 200 (per-feed errors are in the items). `make gen-api`.
   Tests: refreshing all ingests new entries from each active feed; paused and removed feeds are not fetched;
   one feed failing still refreshes the others and reports that feed as `error`; no feeds returns `[]`;
   the endpoint returns 200 with a per-feed list including an errored feed.
3. **API hooks** `frontend/src/api/documents.ts` (`documentKeys`, `useDocuments({limit, offset})`,
   `useDocument(id)`) and `frontend/src/api/feeds.ts` (`useRefreshFeeds` mutation, invalidates
   `documentKeys.all` on success). `src/test/handlers.ts`: default handlers for the three endpoints with a small
   typed fixture set. `formatDate` helper in `src/format.ts`.
   Tests: `formatDate` renders an ISO date with zone as a readable local date, and `null` as nothing.
4. **Article list** `features/articles/ArticleList.tsx` (presentational: title linking to the article page,
   feed title, date, excerpt) and the home route `routes/index.tsx` with `?page=` search param (validated,
   default 1), 25 per page, MUI `Pagination` when `total` > 25. The backend-status block leaves the home page
   (open point 4).
   Tests: loading shows skeleton rows; error shows an alert whose Retry refetches (both retry paths); an empty
   DB says to run Refresh; data shows each article's title (linked to `/articles/<id>`), feed, date and excerpt;
   an untitled article shows "Untitled"; page 2 requests `offset=25`; no pagination when everything fits.
5. **Refresh button** on the list page header (open point 3 for feedback).
   Tests: clicking Refresh disables it ("Refreshing…") while the request runs; afterwards the list reloads and
   shows the new article and the page is back to 1; a snackbar reports "N new articles"; a feed with
   `status: error` is reported by name; a failed request (5xx) shows an error snackbar and the list is kept.
6. **Article page** `routes/article.tsx` at `/articles/$documentId` with `features/articles/ArticleContent.tsx`
   (the one `dangerouslySetInnerHTML`, DOMPurify + `afterSanitizeAttributes` hook, `react/no-danger` disabled for
   that file only) and article typography in the component's `sx` (headings, `pre`/`code` scrolling, images
   `max-width: 100%`, blockquotes). Header: `h1` title, feed · author · date, "Open original" external link, and a
   back link to the list.
   Tests: loading, error with retry, 404 shows "Article not found" with a link back; content renders as HTML;
   `<script>` and `onerror` from the content are gone; links get `target="_blank" rel="noopener noreferrer"`;
   images get `loading="lazy"`; with no `content_html` (stub/failed) it shows the excerpt and a "Read the full
   article on the site" link; a non-number id shows not-found.
7. **Verify in the browser**: `make dev` + `make dev-fe` against the seeded murat feed: list, paging, refresh,
   a long article with code blocks and images. Tweak typography in the theme or `ArticleContent` only.

### Open points
1. **Refresh button needs a backend endpoint.** The only refresh API is per feed (`POST /api/feeds/{id}/refresh`)
   and there's no `GET /feeds` until T-012, so the frontend can't know which feeds exist.
   Options: (a) add `POST /api/feeds/refresh` (all feeds) in this ticket; (b) frontend refreshes the feed ids it
   sees in loaded documents (misses feeds with no articles yet, so a fresh DB can never refresh); (c) leave
   the button to T-013. **Recommend (a):** a few lines over the existing `IngestionService.refresh`, and it's
   the endpoint a "refresh everything" button wants even after T-012.
   *Settled 2026-12-17: (a), `POST /api/feeds/refresh`.*
2. **Which feeds "refresh all" covers.** (a) `active` only; (b) everything but `removed`, like the per-feed
   endpoint. **Recommend (a):** paused means "stop polling this"; refreshing one paused feed stays possible
   per feed. Consequence: the `/qa` stack's fixture feeds are paused, so Refresh there reports 0 feeds and
   the refresh UI is checked by tests plus a needs-you step on the real feed.
   *Settled 2026-12-17: (a), active feeds only.*
3. **Paging and refresh feedback.** (a) Numbered pages (`?page=N`, 25 per page) and after Refresh go back
   to page 1 with a snackbar ("3 new articles", plus "Failed: <feed title>" per failed feed); (b) infinite
   scroll / "Load more", which shifts on refresh (the T-010 carry-over). **Recommend (a):** URL-backed state per
   the frontend skill, back button works, and resetting to page 1 settles the shifting-pages carry-over without
   a keyset cursor.
   *Settled 2026-12-17: (a), numbered pages in `?page=`, 25 per page; refresh resets to page 1 with a snackbar.*
4. **Backend status on the home page.** The T-006 health block is a placeholder. (a) remove it (the list's
   error state already says when the backend is down); (b) keep it as a small status line. **Recommend (a).**
   `/api/health` and `useHealth` stay (no other caller; I'd delete the hook too, re-add when needed).
   *Settled 2026-12-17: (a), remove the block and the unused `useHealth` hook; `/api/health` stays.*
5. **What a click on an article does.** (a) Opens the in-app article page; the page links to the original;
   (b) goes straight to the original site. **Recommend (a):** that's the ticket's article page, and stubs
   (no content) show their excerpt with a link out.
   *Settled 2026-12-17: (a), in-app article page.*

No architecture exceptions needed (point 1 follows router → service → repo).

*Go-ahead 2026-12-17*

## Build log
**Step 1** Red: with a second Vite dev server running for the project, `stack.sh up` failed ("fe did not come
up", `fe.log`: `vite:command-lock` ... "Pass --bypass-lock"). Added `--bypass-lock` (Vite 8 has it); `up`
then started both servers, and `down` left the other Vite running.

**Step 2** Red: 3 service tests (`refresh_all` missing) and the API test (404) failed. `refresh_all` and
`refresh_stale` now share `_refresh_each`: an unexpected exception is rolled back, logged, and reported as that
feed's `error` result ("unexpected error") so the others still run. `POST /api/feeds/refresh` added;
`schema.d.ts` regenerated.

**Step 3** Red: `format.test.ts` failed to import `./format`. Added `formatDate`, `api/documents.ts`
(`useDocuments` keeps the previous page while the next loads), `api/feeds.ts` (`useRefreshFeeds`) and default
MSW handlers with typed fixtures.
Follow-up while starting step 5: the refresh snackbar names failed feeds, but results only carried `feed_id`
and the frontend has no feed list until T-012. `RefreshResult` now holds the `Feed` (with a `feed_id` property)
and `RefreshResponse` gains `feed_title` (same `AliasPath` pattern as `DocumentSummary`). Red: both API tests
failed on the missing `feed_title`.

**Step 4** Red: 11 of the new home-page tests failed (no list, no paging). Built `ArticleList` and the home
route with `?page=` (invalid or 1 → bare `/`). Tests go through the real route tree with a new `renderRoute`
helper, since the page uses router hooks. Added a "past the end" state (page beyond the total) with a link to
page 1. Removed the health block and `api/health.ts`. Deviation: `validateSearch` must return `page: undefined`,
not omit it, or TanStack Router keeps the raw `?page=abc` (the red run showed `offset=NaN`).

**Step 5** Red: the 4 Refresh tests failed (no button). Added `RefreshButton`: disabled "Refreshing…" while
the request runs, then a snackbar ("3 new articles", "No new articles", "Failed: <feed>" as a warning, or
"Refresh failed (500)" as an error) and the page goes back to 1.

**Step 6** Red: all 10 article-page tests failed (empty route). Built the article page and `ArticleContent`.
`useDocument` returns `null` on 404 so the page tells "not found" from a failure; a non-number id renders
not-found without a request. Added the retry-after-success test too. Found that `react/no-danger` only checks
DOM elements (`<Box dangerouslySetInnerHTML>` passed lint), so the HTML sits on a plain `div` inside the
styled `Box`; noted in the frontend skill.

**Step 7** Checked with `make dev` + `make dev-fe` on the real murat feed (25 articles, so one page; paging is
covered by tests and the `/qa` checks). List, Refresh ("No new articles", feed not modified), article pages
with images, a table and headings: no console errors, no horizontal overflow at 1280px. Seen, not fixed:
murat's posts use MathJax, so `$...$` LaTeX shows as raw text (the site renders it client-side); and Blogger's
`<br>` runs leave large gaps in the "Best of" post. Neither changed here.

## Review
`/multi-review` of PR #10 (bugs, ponytail, spec, frontend). Verdict: ready after fixes; no high-risk findings.

Fixed (each with a test that failed first):
- Snackbar flashed an empty blue alert while closing (notice cleared on close). Now `open` is separate from
  the notice. _[bugs, ponytail, frontend]_
- In-article `#` links (footnotes) opened a new tab. The DOMPurify hook skips them. _[bugs, frontend]_
- `/articles/1e2` loaded article 100 (`Number()` accepts exponents). The id must match `^\d+$`. _[bugs]_
- Refresh with no active feeds said "No new articles" as a success; now an info "No active feeds to refresh".
  _[ponytail]_
- The list gave no sign while the next page loaded (`keepPreviousData`). It dims and sets `aria-busy`.
  _[frontend]_
- Refresh waited for the current page's refetch before going to page 1; invalidation is no longer awaited.
  No test (timing only). _[bugs]_
- `refresh_all` fetches feeds one after another in the request: `# shortcut:` comment naming the limit and
  the thread-pool upgrade. _[ponytail, spec]_

Dropped:
- Keep paging visible under a page-load error: Retry and browser back already cover it. _[frontend]_
- "Back to articles" returns to page 1, not the page you came from: acceptable for the POC; the browser's back
  keeps the page. _[frontend]_
- A feed's `h1` styled smaller than its `h2`: nit. _[frontend]_
- A feed paused mid-`refresh_all` still gets fetched: single user, harmless. _[bugs]_
- `formatDate` test fails on machines at UTC+12 or later: the comment states the range. _[bugs]_

### Lessons
- jsdom tests missed the Snackbar exit flash and the `Number()` parsing; both were caught only by reading.
  Asserting what an element shows *during* a transition (right after closing) is a cheap test to add for
  every MUI Snackbar/Dialog.
- Planning should name the empty case of every mutation result (here: no feeds to refresh), not only of
  queries. The frontend skill's four states cover reads, not writes.
- Adding `feed_title` mid-build was a public API change the plan hadn't listed. It was small, but the plan
  step for a UI that names things should check the API actually returns those names.

## Follow-ups
- Murat's LaTeX (`$...$`, rendered by MathJax on the site) shows as raw text, and Blogger `<br>` runs leave large
  gaps: carried to T-017 (Blogger quirks).
- `refresh_all` is sequential inside the request (`# shortcut:`): carried to T-012, which adds more feeds.

## Manual QA
Setup: `make dev` and `make dev-fe` on your own `data/app.db` (the murat feed seeded with `make seed`), then
open http://localhost:5173.

### Walkthrough
- [x] Open http://localhost:5173: "Articles" heading with a Refresh button, then the murat posts newest
  first, each with title, "Metadata · <date>" and a short excerpt.
- [x] Click Refresh: the button reads "Refreshing…" and is disabled, then a message at the bottom left says
  "No new articles" (or "N new articles") and disappears after a few seconds.
- [x] Click an article title: its page shows the title, "Metadata · Murat · <date>", "Open original" and the
  full post with images and headings. Nothing spills sideways.
- [x] Click "Open original": the post opens on the blog in a new tab. A link inside the post also opens in a
  new tab.
- [x] Click "Back to articles": you're back on the list.

### /qa checks
/qa run 2026-12-17 at 9bb8172:
- [x] Empty DB: the home page says "No articles yet. Press Refresh to fetch your feeds."; no console errors. (QA: "No articles yet. Press Refresh to fetch your feeds."; console only Vite debug and the React DevTools hint)
- [x] Empty DB, Refresh: the message says "No active feeds to refresh" (info, not success). (QA: alert "No active feeds to refresh", class MuiAlert-…Info)
- [x] `curl -X POST :8100/api/feeds/refresh` with only paused fixture feeds: 200 and `[]`. (QA: `HTTP/1.1 200 OK`, body `[]`)
- [x] Seeded fixtures (paused feeds): the list shows the fixture articles with feed titles and dates; a stub
  article's page shows its excerpt and "Read the full article on the site". (QA: rows like "Metadata · Dec 9, 2026", "Hamel's Blog · Jun 2, 2024"; stub "A talk I gave elsewhere" shows its excerpt and "Read the full article on the site" → https://hamel.example.com/)
- [x] A full article page: content renders, `pre` blocks scroll inside the column, images fit the column, no
  horizontal page scroll at 1280px; content links have `target="_blank"` and `rel="noopener noreferrer"`. (QA: `pre` overflow-x auto, 852px = column width; image 400px in an 852px column, `loading=lazy`; all 26 content links `_blank noopener noreferrer`; no page overflow at 1280px)
- [x] Paging: with more than 25 articles (fixtures plus inserted rows), page numbers show; clicking 2 changes
  the URL to `?page=2` and shows the next articles; browser back returns to page 1. `?page=abc` shows page 1;
  `?page=99` shows "past the end" with a link to the first page. (QA: 31 docs (6 fixtures + 25 inserted); page 2 → `?page=2` with the 6 remaining; back → `/`; `?page=abc` → page 1 at `/`; `?page=99` → "This page is past the end of the list. Go to the first page" → `/`)
- [x] `/articles/99999` and `/articles/abc` show "Article not found" with "Back to articles". (QA: both h1 "Article not found", "Back to articles" → `/`)
- [x] API stopped: the home page shows "Couldn't load articles" with Retry; after the API is back, Retry shows
  the list. Same on an article page. (QA: "Couldn't load articles (502)" and "Couldn't load the article (502)"; Retry after start-api loaded both. Console shows the expected browser "Failed to load resource" 502/404 lines from these checks only)
- [x] Refresh with the API stopped: an error message "Refresh failed (…)"; the list stays and the button is
  enabled again. (QA: "Refresh failed (502)", list kept, Refresh enabled)
- [x] Keyboard: Tab reaches Refresh, the article links and the page numbers with a visible focus outline. (needs you: all reachable by Tab; article links get a 1px focus outline, but Refresh and the page numbers use MUI's focus fill instead of an outline, and a focused page number looks much like the selected one. Judge whether that is visible enough; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T//blog-agg-qa/screens/10-focus-refresh.png, /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T//blog-agg-qa/screens/10-focus-page.png)
- [x] Real feed refresh reporting new articles and a failed feed by name (needs a live feed; the QA stack has
  only paused fixtures). (needs you: the QA stack has only paused fixture feeds, so nothing is fetched. Tests cover the "N new articles" and "Failed: <feed>" messages)

Explainer: ~/explainers/2026-12-17-T-011-article-list-and-page.html at a604d1e

Walkthrough and needs-you checks (keyboard focus, live refresh) confirmed by the user 2026-12-17 ("looks good").
