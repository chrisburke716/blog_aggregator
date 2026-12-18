---
id: T-013
title: "FE: manage feeds + filter by feed"
milestone: M3
status: done
blocked_by: [T-011, T-012]
---

## Scope
- Add-feed dialog, feed list with remove
- Filter article list by feed

## Carried over
- From T-012: `POST /api/feeds` returns 201 for a new feed and 200 for one already followed (say "already
  following"); a removed feed re-added comes back with its articles. `GET /api/feeds` lists the feeds I follow
  (not removed, not candidates), the same feeds whose articles the list shows; use it for the feed filter.
- From T-012: `POST /api/feeds` error bodies are `ErrorDetail`: 422 `detail` is a string ("No feed found at
  ...") or, for a non-http(s) URL, FastAPI's validation list; 502 is a string. Show the string; give the list a
  generic "Enter an http(s) URL". Adding can take a few seconds (two fetches): disable the button while pending.

## Plan

Frontend only: the API from T-012 already covers add, list and remove, and `GET /api/documents?feed_id=`
filters. No backend or schema changes, no `make gen-api`. This builds the first slice of the **Feeds** view
from [views-and-states.md](../views-and-states.md): All feeds or one feed, picked from a sidebar, filters in
the URL. Triage actions (save, dismiss, done) and the Suggestions/Library views are M6, not here.

Everything below is user-visible except step 1.

1. **Feeds API hooks** (`api/feeds.ts`, `test/handlers.ts`). `feedKeys`, `useFeeds()` (GET), `useAddFeed()`
   (POST; result says whether the feed is new from the 201/200 status), `useRemoveFeed()` (DELETE). Add and
   remove invalidate feeds and documents. Error text: a string `detail` is shown as is, FastAPI's validation
   list becomes "Enter an http(s) URL". Default MSW handlers for the three endpoints. Tests:
   - adding a new feed reports "created"; adding one already followed reports "already following"
   - a 422 with a string detail surfaces that string; a 422 validation list surfaces "Enter an http(s) URL";
     a 502 surfaces its string
2. **Feeds view layout + sidebar** (`routes/__root.tsx` or a new `features/feeds/FeedSidebar.tsx`,
   `routes/index.tsx`). The article list page gets a left sidebar: "All feeds", then each followed feed by
   title (falling back to its URL), with the current one marked (`aria-current`). Paused feeds get a "paused"
   label. The nav entry "Home" becomes "Feeds"; the page heading "Articles" becomes "All feeds". Tests:
   - the sidebar lists every followed feed and links each to its page
   - "All feeds" is marked current on `/`, the feed is marked current on its page
   - a feed without a title shows its URL
   - sidebar loading and error states (the article list still renders when the feed list fails)
3. **Per-feed page** (`routes/feed.tsx` at `/feeds/$feedId`, register in `router.ts`; the list body of
   `routes/index.tsx` is shared, not copied). Heading is the feed title with a link to its site, then the same
   article list filtered by `feed_id`, with `?page=` paging and Refresh as on `/`. A feed's last fetch error
   (`last_fetch_status`/`last_fetch_error`) shows as a warning above the list. Tests:
   - `/feeds/2` lists only feed 2's articles (the request carries `feed_id=2`)
   - an id that isn't a followed feed (unknown or removed) shows "You don't follow this feed" with a link to
     All feeds, not an empty list
   - a feed whose last fetch failed shows the error
   - paging keeps the feed (`/feeds/2?page=2`)
4. **Add feed** (`features/feeds/AddFeedDialog.tsx`, button in the sidebar). Dialog with a URL field
   ("feed or homepage URL"); the submit button is disabled and says "Adding…" while pending. On success the
   dialog closes and the app goes to the feed's page; an already-followed feed shows "Already following
   <title>" there instead of silently doing nothing. Errors stay in the dialog with the URL kept. Tests:
   - submitting a URL adds the feed and lands on its page; the sidebar shows it without a reload
   - an already-followed URL lands on its page with the "already following" message
   - a "No feed found" error shows in the dialog, the URL stays, and the dialog stays open
   - the button is disabled while the request is pending
5. **Remove feed** (button on the per-feed page, `features/feeds/RemoveFeedDialog.tsx`). Confirm dialog:
   "Stop following <title>? Its articles are hidden; adding the feed again brings them back." On confirm:
   DELETE, go to All feeds, the feed leaves the sidebar and its articles leave the list. Tests:
   - confirming removes the feed and returns to All feeds without it
   - cancelling changes nothing
   - a failed remove shows an error and keeps the feed
6. **Verify**: `make check`, then Manual QA (step 6 of the workflow) against the fixture feeds and the real
   murat + hamel feeds.

Resolves nothing open in the tracker; implements part of Q-01/Q-07 (Feeds view, per-feed pages, filters in
the URL).

Out of scope, on purpose: per-feed refresh button (Refresh stays "all feeds"), pause/resume (no API), linking
the article page's feed name to the feed page (cheap, but not asked; say if you want it), OPML (T-018).

### Open points

1. **URL for one feed's articles.** (a) `/feeds/$feedId`, a page per feed; (b) `/?feed=2`, a filter on the
   one list. **Recommend (a):** Q-07 settled "per-feed pages", and a feed page is where remove, fetch errors
   and later its LLM profile (Q-11) live. It still reuses the same list component and endpoint, so the
   "one list, filters in the URL" rule holds (`?page=` and future filters stay query params).
   *Settled 2026-12-18: (a), `/feeds/$feedId`.*
2. **Where adding and removing live.** (a) "Add feed" in the sidebar, "Remove" on the feed's page; (b) a
   separate "Manage feeds" page with a table (status, last fetch, remove) and an add button. **Recommend
   (a):** no extra page, and the feed's page already shows its status and error. A manage table can come
   with OPML (T-018) if the feed count grows.
   *Settled 2026-12-18: (a), no manage page.*
3. **Removing asks for confirmation.** (a) Confirm dialog; (b) remove at once with an "Undo" snackbar;
   (c) no confirmation. **Recommend (a):** removal is soft and re-adding restores the articles, so it isn't
   destructive, but it's one click away from the heading and hides every article of the feed. Undo (b) would
   need re-adding through `POST /api/feeds`, which refetches the feed: slower and can fail.
   *Settled 2026-12-18: (a), confirm dialog; undo is overkill.*
4. **Rename "Home" → "Feeds" and "Articles" → "All feeds".** Matches the view names in
   views-and-states.md, which become nav entries once Suggestions and Library exist. **Recommend: yes.**
   *Settled 2026-12-18: yes.*
5. **Layout width.** The app uses a `md` (900px) content column; a sidebar needs room. (a) Widen the article
   list pages to `lg` with a ~240px sidebar, article page stays `md` for reading; (b) keep `md` everywhere
   and squeeze. **Recommend (a).**
   *Settled 2026-12-18: (a).*

No architecture exceptions needed.

*Go-ahead 2026-12-18*

## Build log

**Step 1** Feeds hooks. Red: `feeds.test.tsx` failed with `useAddFeed is not a function` (6 tests). Green after
`useFeeds`/`useAddFeed`/`useRemoveFeed` in `api/feeds.ts`. `useAddFeed` reads `result.data` itself instead of
`ensureOk`, which would lose the 201/200 distinction and the readable `detail`. MSW fixtures `metadataFeed` and
`untitledFeed` (paused, no title) are named consts: `noUncheckedIndexedAccess` makes `feeds[0]` possibly undefined.

**Step 2** Feeds layout + sidebar. Red: `FeedSidebar.test.tsx` (6) and the updated shell test failed: no "Feeds"
navigation, nav still said "Home". Green with a pathless `feedsLayoutRoute` (`routes/feeds.tsx`, `lg`
container, 240px sidebar) holding `/` and `/feeds/$feedId`. The root shell no longer sets a width; the article
and not-found pages wrap themselves in an `md` container. The article list body moved from `routes/index.tsx` to
`features/articles/ArticlesView.tsx` (adds `feedId`; its "first page" link is relative to the current route).
The sidebar lists are `div`s of links (a `ul` may only hold `li`), which also keeps existing `listitem` counts
right; `ArticleList` got `aria-label="Articles"` because the busy test picked the first list on the page.
`feedName` (title, else URL) sits in `format.ts`.

**Step 3** Per-feed page. Deviation: the route was written before its tests, because the sidebar's "current
feed" test needs `/feeds/$feedId` to exist. To check the tests, they were run against a deliberately broken
build (no `feed_id`, no fetch-error alert, no not-followed state, first-page link to `/`): 6 of 8 failed, the two
loading/error-state tests aside. The feed is looked up in the followed-feeds list, so an unknown, removed or
malformed id all show "You don't follow this feed".

**Step 4** Add feed. Red: `AddFeedButton.test.tsx` (6) failed with no "Add feed" button. Green with
`features/feeds/AddFeedButton.tsx` at the top of the sidebar: a dialog whose form unmounts on close (so reopening
starts empty), and a snackbar ("Following X" / "Already following X") that lives in the sidebar, so it survives
the navigation to the feed's page. Added beyond the plan: Add is disabled while the field is empty, and a test that
reopening starts empty. No `autoFocus` on the field: `jsx-a11y/no-autofocus` forbids it (MUI focuses the dialog).

**Step 5** Remove feed. Red: `RemoveFeedButton.test.tsx` (4) failed with no "Remove feed" button. Green with
`features/feeds/RemoveFeedButton.tsx` beside Refresh on the feed page; the confirm dialog's body unmounts on close,
so an old error doesn't come back. Deviation: no "Stopped following" snackbar. The button lives on the feed page,
which unmounts when it navigates to All feeds, so the snackbar would need to move up to the layout; the feed
leaving the sidebar and the landing on All feeds already show it worked. Articles leaving the list comes from the
same invalidation (`feeds` + `documents`) the sidebar test proves for feeds; there's no separate test for it.

**Step 6** Verify. `make check` green (65 frontend tests). jsdom prints "Not implemented: Window's scrollTo()"
from the router's navigation in tests; it's noise, not a failure. Manual QA follows as its own workflow step.

## Review

`/multi-review` on PR #13 (bugs, ponytail, spec, frontend). Every fix below got a failing test first.

Fixed:
- **Adding a feed flashed "You don't follow this feed"** (all four reviewers). The app went to the new feed's page
  before the feeds refetch landed. `useAddFeed` now awaits the invalidation, so "Adding…" lasts until the list is
  fresh. The test needed a 50ms delay on the refetch to go red; without it MSW answered before the page rendered.
- **Refresh left feed status stale** (bugs, ponytail, spec). `useRefreshFeeds` now invalidates feeds too, so the
  "Last fetch failed" warning and titles update.
- **Closing a dialog mid-request lost the follow-up** (bugs, frontend). The mutations moved up into
  `AddFeedButton`/`RemoveFeedButton`, and Escape, backdrop and Cancel do nothing while pending.
- **`site_url` went into `href` unchecked** (frontend). It comes from the feed's own `<link>`; "Visit site" now
  shows only for http(s).
- **`type="url"` blocked bare domains with the browser's popup** (bugs, frontend). The form is `noValidate`, so
  "example.com" reaches the API and shows "Enter an http(s) URL".
- **"Back to articles" left over from the rename** (spec, frontend): now "Back to all feeds".
- **No test that a removed feed's articles leave the list** (spec): the remove test now checks All feeds asks for
  articles again.

Dropped:
- **Remove may flash "not followed"** (bugs, med). Not real: the navigation runs before the not-awaited refetch
  can land, as ponytail also noted. Awaiting it here would cause the flash, so it stays not awaited, with a comment.
- **A failed background refetch replaces cached data with an error** (bugs, med). This is the existing pattern in
  `ArticlesView` (the frontend skill's two retry paths), not new here.

After review, from the user's walkthrough:
- **Re-adding a removed feed said "Already following"**. The API answers 200 for any URL already in the DB, removed
  ones included, and its response (now `active`) can't tell them apart. `useAddFeed` now treats a 200 as "already
  following" only if the feed was in the cached followed list before the add; with no cached list it trusts the
  status. Red first: a UI test re-adding a feed missing from the list expected "Following Simon".

### Follow-ups
- A "manage feeds" table (status, last fetch, remove) was declined for now; carried to T-018 in case an OPML
  import makes the sidebar too long.
- Not planned, on purpose (see Plan): per-feed refresh, pause/resume (no API), linking the article page's feed
  name to its feed page. Re-adding a *paused* feed says "Already following" though the add reactivates it.

### Lessons
- A test that only waits with `findBy…` can't catch a flash of a wrong state. When a page depends on a refetch
  after navigation, assert the wrong state is absent right after the navigation, with a slow handler.
- Per-call `mutate(..., { onSuccess })` callbacks die with the component. Keep a mutation in the component that
  outlives the dialog. Worth a line in the frontend skill.
- Writing step 3's route before its tests (because step 2's test needed the route) was cleaner as one step:
  plan steps that share a route should be one step.

## Manual QA

Run with `make dev` + `make dev-fe` on your real DB (murat + hamel), or `make seed-fixtures` for offline feeds.

### Walkthrough
Run by the user 2026-12-18: all good, including re-adding a removed feed (says "Following").
- [x] Open http://localhost:5173. The nav says "Feeds", the heading says "All feeds", and a sidebar on the left lists
      "All feeds" (highlighted) and each feed you follow, with an "Add feed" button above.
- [x] Click a feed in the sidebar. Its page opens at `/feeds/<id>`: the feed's title, a "Visit site" link, Remove
      and Refresh buttons, and only that feed's articles. The feed is highlighted in the sidebar.
- [x] Click "Add feed", enter a blog's homepage URL (e.g. `https://simonwillison.net`), press Add. The button says
      "Adding…", then the dialog closes, the new feed's page opens with its articles, it appears in the sidebar,
      and a snackbar says "Following <title>".
- [x] On that feed's page, click "Remove feed", read the confirm text, press Remove. You land on All feeds, the
      feed is gone from the sidebar and its articles from the list.

### /qa checks
/qa run 2026-12-18 at 1c1597c: all 11 checks re-run after the re-add fix, same results. Earlier run at 6908e14:
- [x] Adding a URL you already follow opens its page with "Already following <title>". (QA: POST mocked to 200 with feed 2, since re-adding needs a real http feed; landed on `/feeds/2`, snackbar "Already following Metadata")
- [x] Adding `https://example.com` (no feed) shows "No feed found…" in the dialog; the URL stays; the dialog stays open. (QA: POST mocked to the API's 422 to stay offline; error in dialog, field kept `https://example.com`)
- [x] Adding `example.com` (no scheme) shows "Enter an http(s) URL" in the dialog, not a browser popup. (QA: real API 422, message shown in the dialog)
- [x] Cancel on the add dialog closes it; reopening shows an empty field and no old error. (QA: field "", 0 old errors)
- [x] Cancel on the remove dialog keeps the feed and stays on its page. (QA: dialog "Stop following Hamel's Blog?", after Cancel still on `/feeds/1`, feed in sidebar)
- [x] `/feeds/99999` and `/feeds/abc` show "You don't follow this feed" with a link back to All feeds. (QA: both, link href `/`)
- [x] A feed with more than 25 articles pages with `?page=2`, the feed stays selected, and the sidebar keeps
      "All feeds" un-highlighted. (QA: feed 2 padded to 30 articles in the temp DB; `/feeds/2?page=2` shows 5, Metadata `aria-current=page`, All feeds none. The first script counted 25 because it read the previous page kept while loading; re-checked after the list stopped being busy)
- [x] A paused feed (fixture feeds are paused) shows "paused" under its name in the sidebar. (QA: both fixture feeds show "paused")
- [x] Layout: the sidebar sits left of the list at desktop width, long feed titles truncate in the sidebar
      and wrap in the page heading; the article page is still the narrower reading width. (QA: at 1440px sidebar x=144 w=240, list x=416 w=880; long title ellipsized in sidebar, 3 lines in heading; article column w=852 (md). Screenshots `/var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa/screens/9-long-title.png`, `9-article-width.png`)
- [x] No console errors or warnings while doing the above. (QA: only the browser's "Failed to load resource: 422" lines for the two deliberate error checks, plus Vite/React DevTools info)
- [x] `curl -s localhost:8100/api/feeds` after a remove no longer lists the feed (API agrees with the UI). (QA: removed Hamel's Blog in the UI, landed on `/`, gone from sidebar; API lists ids `[2]`)

Explainer: ~/explainers/2026-12-18-T-013-feeds-view.html at 1c1597c
