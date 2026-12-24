---
id: T-033
title: "FE: linked articles, suggested feeds, follow"
milestone: M7
status: done
blocked_by: []
---

## Goal
See linked articles in Suggestions, see where they came from, and follow the feeds worth following.

## Scope
- Suggestion rows from a feed you don't follow show it (e.g. "via <feed> · not followed").
- Article page: a "Linked articles" section at the bottom, and a "Linked from" line on linked articles.
- Suggested feeds: a section in the Feeds sidebar (candidate feeds sorted by saved articles, with counts).
  Each opens the existing per-feed page (`/feeds/$feedId`), which shows a Follow button instead of Remove.
- Follow moves the feed into the followed list and refreshes its articles.

Done: all four, verified by tests, `/qa` and the walkthrough.

## Out of scope
- Graph view (T-034). Declining a suggested feed (Q-11, deferred).

## Carried over
From T-032 (2026-12-23):
- Every `DocumentSummary` has `feed_status`; `candidate` marks a suggestion from a feed you don't follow.
- `GET /api/documents/{id}` has `links` (in page order; links extracted before T-032 are in URL order) and
  `linked_from` (newest first), both `DocumentSummary` lists, possibly empty.
- `GET /api/feeds/candidates`: candidate feeds with `articles`, `saved`, `cited_by`, already sorted (saved, then
  cited_by, then articles). Unpaginated, ~300 today.
- `GET /api/feeds/{id}` returns a candidate (the candidate feed page's title); `GET /api/documents?feed_id=<id>`
  lists its articles.
- Follow is `POST /api/feeds` with the candidate's `feed_url` (200, `status: active`); invalidate feeds, candidates
  and document lists after it. All feeds already passes `followed: true`.

## Plan
Frontend only: no backend, schema or migration changes. Resolves the "follow feed" half of Q-02. Q-11 (declining
suggested feeds) stays deferred.

1. **Feed hooks** (`api/feeds.ts`, `test/handlers.ts`). Feed query keys nest under `['feeds']`: `followed`,
   `candidates`, `detail(id)`. Invalidating `feedKeys.all` then also refreshes candidates and the open feed's page.
   New `useCandidateFeeds()` (`GET /api/feeds/candidates`) and `useFeed(id)` (`GET /api/feeds/{id}`, `null` on 404,
   like `useDocument`). `useAddFeed` reads the followed list from its new key. Follow uses `useAddFeed` with the
   candidate's `feed_url`; no new mutation. Tested through steps 4 and 5. Not user-visible by itself.
2. **"Not followed" on article rows** (`features/articles/ArticleList.tsx`, `format.ts`). A row whose
   `feed_status` is `candidate` reads "via <feed> · not followed · <date>". The feed name links to the feed's page.
   Tests: a candidate row shows "via X · not followed" and links to `/feeds/<id>`; a followed row looks the same as
   before. User-visible: Suggestions, Library, a candidate feed's page.
3. **Article page links** (`routes/article.tsx`, new `features/articles/LinkedArticles.tsx`). A "Linked articles"
   section at the bottom lists `links` in API order. Each item has the title (links to its article page) and a
   "feed · not followed · date" line. The section is hidden when `links` is empty. A "Linked from" line under the
   byline lists `linked_from` titles as links to their article pages, and is hidden when empty.
   Tests: links show in order and open their article pages; candidate links say "not followed"; no section and no
   line when both lists are empty; "Linked from" lists every linking article. User-visible.
4. **Suggested feeds in the sidebar** (`features/feeds/FeedSidebar.tsx`, possibly split out as
   `SuggestedFeeds.tsx` to stay under 150 lines). A "Suggested feeds" heading under the followed list. Candidates
   are listed in API order with a count line, and each links to `/feeds/$feedId`. Loading (skeleton), error (Alert
   + Retry), empty ("No suggested feeds yet"), data. Tests: all four states, order and counts, a link opens the
   feed page, and the open point 2 cap/expand behavior. User-visible.
5. **Candidate feed page + Follow** (`routes/feed.tsx`, new `features/feeds/FollowFeedButton.tsx`). The page looks
   the feed up with `useFeed(id)` instead of the followed list. Active or paused: as today (Remove). Candidate:
   subtitle "Suggested feed: not followed", a Follow button instead of Remove, and its articles below. Removed,
   unknown or malformed id: today's "You don't follow this feed". Follow posts `feed_url`. While pending it says
   "Following…", errors show inline, and on success the page shows Remove and the feed moves to the followed list.
   Tests: candidate page shows Follow and not Remove; followed page shows Remove and not Follow; Follow posts the
   feed URL, then the page shows Remove and the sidebar lists the feed under followed, not suggested; Follow
   failure shows the error and keeps Follow; removed feed and 404 show "You don't follow this feed". Existing
   feed page tests move to the `GET /api/feeds/{id}` handler. User-visible.
6. **Verify.** `make check`; browser check on the worktree's copy of the real DB (fixtures have no links):
   Suggestions rows, article page sections, sidebar list, follow a candidate.

### Open points
1. **Suggestion row label.** (a) "via <feed> · not followed · date" on candidate rows, with the feed name
   linking to its page, where Follow lives. (b) The same text, no link. Both: the label shows wherever a candidate
   row appears (Suggestions, Library, the candidate's own page, linked-article lists), since rows are shared.
   **Recommend (a):** from a suggestion you like, one click reaches Follow. Followed rows stay unlinked, so
   nothing changes for them.
   *Settled 2026-12-23: as recommended.*
2. **Suggested feeds list size and counts** (~300 candidates, most with 0 saved). (a) The first 10, then a
   "Show all (N)" toggle that expands in place. (b) All of them, so the sidebar scrolls long. (c) Only
   candidates with at least 1 saved article. Count line: "2 saved · cited by 3 · 5 articles", or shorter
   "2 saved · 5 articles". **Recommend (a)** with "2 saved · cited by 3". These are the two sort keys, and the
   article count shows on the feed page anyway.
   *Settled 2026-12-23: as recommended.*
3. **Linked from / Linked articles look.** Linked articles: a plain list at the bottom (title + feed line), no
   save/dismiss buttons, all entries, hidden when empty. Linked from: one line under the byline, "Linked from
   <title>, <title>", every entry (usually 1-2), hidden when empty. **Recommend as written:** actions live on
   each article's own page, and the lists stay small.
   *Settled 2026-12-23: as recommended.*
4. **After Follow.** No confirm dialog (Remove undoes it), and you stay on the page, which switches to Remove.
   There is no Snackbar (frontend skill: when the row stays, the toggled button is the feedback). Removed feeds
   keep today's "You don't follow this feed" page with no Follow button, since re-following removed feeds is
   outside this ticket. **Recommend as written.**
   *Settled 2026-12-23: as recommended.*

No architecture exceptions needed.

*Go-ahead 2026-12-23*

## Build log
**Step 1** Feed keys nest under `['feeds']` (`followed`, `candidates`, `detail(id)`); `useCandidateFeeds`, `useFeed`
(null on 404). MSW gets a candidate feed fixture, `GET /api/feeds/candidates` and `GET /api/feeds/:id` (registered
before `:id` would swallow "candidates"). No tests of its own: steps 4 and 5 test it through the sidebar and feed page.

**Step 2** Red: "a suggestion from a feed I don't follow…" failed with no `via` text. New `SourceLine` renders the
byline for article rows and the article page, so the article page byline gets "via … · not followed" too (deviation:
the plan named rows only; one component keeps them the same).

**Step 3** Red: the link-order and "Linked from" tests failed, with no "Linked articles" region and no "Linked from"
text. Added `LinkedArticles` (a section labelled by its h2, rows using `SourceLine`) and `LinkedFrom` (one line
under the byline). Both render nothing when their list is empty.

**Step 4** Red: all 6 new sidebar tests failed, with no "Suggested feeds" region. Added `SuggestedFeeds` (a section
under the followed list): skeleton, error + Retry, empty sentence, the first 10 with "Show all (N)" / "Show fewer",
and "N saved · cited by M" per feed.

**Step 5** Red: the 4 new feed-page tests failed (no Follow, a candidate showed "You don't follow"), plus 4 existing
tests once their handlers moved to `GET /api/feeds/1`. The page now loads one feed with `useFeed`. Candidate: "Suggested
feed: not followed" and `FollowFeedButton` (posts `feed_url` through `useAddFeed`, "Following…", inline error).
Removed, 404 or a non-numeric id: "You don't follow this feed". Deviations: the button reads "Follow feed" to match
"Remove feed"; the candidate fixture moved to id 9 (AddFeedButton's new feed is id 3). Found while building: invalidation
refetches only active queries, so re-adding a removed feed whose page was cached flashed "You don't follow this feed".
Feed invalidation now uses `refetchType: 'all'`. Test: "re-adding a removed feed whose page was seen…" was red without it.

**Step 6** `make check` green (338 backend, 184 frontend). Browser check on a QA stack with a copy of the worktree
DB: 14 candidate rows on Suggestions read "via … · not followed"; "Linked from" and "Linked articles" render on real
articles; the sidebar lists 299 suggested feeds behind "Show all"; following METR switched the page to Remove feed
and moved it to the followed list, with no console errors. Found: Follow takes as long as Add feed, because the
backend refreshes the feed inside the POST, fetching each stub article's page (~40 s for OpenAI Developers' 107
articles). The button says "Following…" the whole time. Not changed here. Noted for review/QA.

## Review
`/multi-review` on PR #34 used four reviewers: bugs, ponytail, spec and frontend.

Fixed:
- A candidate feed's page showed Refresh, and the empty text said "Press Refresh". Refresh only fetches followed
  feeds (bugs, spec, frontend). Candidates now have no Refresh, and the empty text is "No articles from this feed
  yet. Follow it to fetch them."
- Saving an article didn't update the Suggested feeds' "N saved" counts or their order (frontend).
  `useDocumentAction` also invalidates `feedKeys.candidates`.
- A failed background refetch replaced a loaded feed page with the error Alert. This predates T-033, but
  `refetchType: 'all'` makes it happen more often (frontend). The page now shows the Alert only when it has no data.
- Suggested feed links dropped the Top sort that followed links keep (bugs). The sidebar's `NavItem`,
  `activeOptions` and `keepSort` moved to `features/feeds/feedNav.ts`, and both lists use them.
- The inline links in "Linked from" and "via <feed>" were marked by color only (frontend, WCAG 1.4.1). They now use
  `underline="always"`.
- `useRemoveFeed`'s comment still named the followed list (bugs).

Each fix has a test, and all 4 behavior tests were red before the fix. `renderWithProviders` now returns its
`queryClient`, so the refetch test can wait on the query state.

Dropped:
- A suggested feed past the first 10 isn't highlighted until you click Show all (bugs, nit). Rare, and the page
  heading names the feed.
- Huge numeric ids show "Couldn't load the feed" instead of "not followed" (bugs, nit, low). Only reachable by
  typing such a URL.
- An untitled candidate reads "an untitled feed" in bylines but its URL in the sidebar (ponytail, nit).
  `DocumentSummary` has no `feed_url`, and a backend field isn't worth it for this.
- "via X · not followed" on a candidate's own page (bugs). Settled by open point 1.

### Lessons
- Reusing a page for a new kind of entity (a candidate on the feed page) needs a pass over every control on it,
  not only the one the ticket names. Remove was swapped for Follow, but Refresh and the empty text weren't checked.
- The browser check found the slow Follow; tests with instant MSW responses can't show that. Keep running a
  real-data browser check in the build for user-facing flows that hit the network.

## Manual QA
Run from this worktree (`make dev` + `make dev-fe` print their URLs). The worktree's `data/app.db` is a copy of
main's, with linked articles and ~300 suggested feeds. `/qa` runs on a copy of it (the fixtures have no links).

### Walkthrough
1. [x] Open Suggestions and scroll until a row reads "via <feed> · not followed · <date>". Expected: the feed name is
   an underlined link; rows from feeds you follow look as before.
2. [x] Open that article. Expected: the byline reads "via <feed> · not followed" and a "Linked from <title>" line
   under it names the article that linked here; clicking that title opens the linking article.
3. [x] On the linking article, scroll to the bottom. Expected: a "Linked articles" section lists what it links to,
   each with its feed line; clicking one opens it.
4. [x] Open Feeds and look below your feeds. Expected: "Suggested feeds" lists 10 feeds with "N saved · cited by M",
   and "Show all (N)" expands the list.
5. [x] Open a suggested feed. Expected: "Suggested feed: not followed", a Follow feed button, no Remove or Refresh,
   and its articles below. Press Follow feed. Expected: "Following…" (can take up to a minute: the backend fetches
   the feed's articles), then Remove feed and Refresh show, and the feed moves from Suggested feeds to your feeds.

Walkthrough ticked 2026-12-24 by the user. Follow's long wait, and the page looking finished after you navigate
away and back mid-fetch, are carried to [T-038](T-038-feed-fetch-progress.md).

### /qa checks
/qa run 2026-12-23 at 4f365e6 (QA stack on a copy of the worktree DB; check 4 on the fresh empty DB first):
1. [x] A followed feed's page: Remove feed and Refresh, no Follow, no "Suggested feed" line. (QA: /feeds/1 shows Remove feed and 1 Refresh, 0 Follow feed, 0 "Suggested feed" lines; 1-followed.png)
2. [x] A removed feed's page and `/feeds/999999`: "You don't follow this feed", no Follow. (QA: feed 11 removed via DELETE (204) on the QA copy; /feeds/11 and /feeds/999999 both show the heading, 0 Follow feed; 2a-removed.png, 2b-unknown.png)
3. [x] Suggested feeds with the API down: the sidebar shows "Couldn't load suggested feeds" with Retry, and Retry
   loads them once the API is back. (QA: candidates stubbed to 502 showed "Couldn't load suggested feeds (502)" + RETRY; after unstubbing, Retry loaded 10 links; 3-error.png)
4. [x] An empty DB: the sidebar says "No suggested feeds yet…". (QA: fresh DB sidebar reads "No suggested feeds yet. They come from links in the articles you read."; 4-empty.png)
5. [x] Show all, then Show fewer: the list goes from 10 to all and back. The suggested feed you're on is highlighted. (QA: "Show all (299)" gave 299 links, Show fewer back to 10; the opened suggested feed's link has aria-current=page; 5-highlight.png)
6. [x] An article with neither links nor linked_from: no "Linked articles" section, no "Linked from" line. (QA: /articles/30: 0 "Linked articles" regions, 0 "Linked from" lines; 6-nolinks.png)
7. [x] A failed Follow (POST stubbed to 502): the error shows under the button, and Follow feed stays enabled. (QA: POST stubbed to 502 {detail}: "Fetching the URL failed" shown under the button, Follow feed enabled; 7-follow-error.png)
8. [x] On Feeds with Top selected, a suggested feed link keeps `?sort=priority`. (QA: first suggested link href /feeds/75?sort=priority)
9. [x] Contrast: "via"/"Linked from" link text and the "N saved · cited by M" line are at least 4.5:1 on the page
   background. (QA: via/Linked from links rgb(31,111,107) on rgb(247,245,240) 5.44:1; counts line text.secondary (black 0.6 blended) 5.6:1; byline text 14.98:1)
10. [x] Keyboard: Tab reaches the suggested feed links, Show all and Follow feed, with a visible focus outline. (QA: Tab reaches a suggested link (focus bg rgba(0,0,0,0.12)), Show all and Follow feed (MUI focus ripple visible in screenshots); 10-focus-*.png)
11. [x] No console errors or warnings on Suggestions, an article with links, a candidate feed page and after Follow. (QA: no errors/warnings on Suggestions, /articles/1395, /articles/1327, /feeds/154 and after following feed 100 (real fetch, now in followed list); the only console line was the 502 from check 7's deliberate stub)
12. [x] Looks: the sidebar's Suggested feeds section, the Linked articles section and the candidate feed header sit
    well with the rest of the page. (user 2026-12-24: looks good. needs you: layout taste; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-8/screens/12-sidebar.png, 12-linked-articles.png, 12-candidate-header.png)

Explainer: ~/explainers/2026-12-23-T-033-linked-articles-follow.html at 71b8d27

## Carried over
- Follow / Add feed wait for the first fetch inside the request (~40 s), and the page looks finished after you
  navigate away mid-fetch: [T-038](T-038-feed-fetch-progress.md).
