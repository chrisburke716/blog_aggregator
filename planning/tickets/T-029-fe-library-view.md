---
id: T-029
title: "FE: Library view (Queue, Done)"
milestone: M6
status: done
blocked_by: []
---

## Goal
A reading queue: what I saved and haven't finished, and a record of what I finished.
Views: [views-and-states.md](../views-and-states.md).

## Scope
- Library page with tabs, kept in the URL: Queue (saved, not done; newest saved first) and Done (done, saved or
  not; newest done first).
- Row actions: done and unsave in Queue; undo done in Done.

## Out of scope
- Rating ("this was great", M8). Bulk actions.

## Open points (settle in /plan-ticket)
- **Row actions and undo**: reuse T-028's action buttons and undo snackbar; check what fits once T-028 lands.

## Carried over
- From T-027 review: `ListSort` in `frontend/src/api/documents.ts` is `Exclude<DocumentSort, 'newest'>`, so after
  T-027 it also allows `'triaged' | 'done'`, which the Feeds Newest/Top toggle never produces. Narrow it to
  `'priority'` for the Feeds list, or give the Library tabs their own sort type.
- From T-028 (settled 2026-12-22): add Library to the top nav (Suggestions · Feeds · Library) with the page, so
  the nav never links to a missing page. Undo shows a snackbar only when an action takes the row out of the
  current view (in Library: done and unsave in Queue, undo done in Done).

## Plan
Frontend only: T-027's API already has the filters (`triage`, `done`) and sorts (`triaged`, `done`). All
user-visible except step 1.

1. **Types and reverse moves.** `api/documents.ts`: narrow `ListSort` to `'priority'` (Carried over; the Feeds
   toggle's only non-default sort). `reverseAction` also covers `unsave`→`save` and `undone`→`done`, so Library's
   undo can reverse them. Tests: the reverse of each undoable action is the move that brings the row back.
2. **Choosing a row's buttons.** `ArticleActions` takes `actions` (which of Save, Dismiss, Done to show; default
   all three) in place of `showDismiss`; the article page passes the same set it shows today. `ArticleList` and
   `ArticlesView` pass it through. Tests: a row shows only the buttons asked for; the article page still shows
   Dismiss only on a dismissed article.
3. **Library route and nav.** `routes/library.tsx` at `/library`, top-level under root, `Container maxWidth="md"`
   like Suggestions. Search params: `tab` (`done`, or absent for Queue) and `page`; switching tabs drops `page`.
   MUI `Tabs` with each tab a router link, so the URL and the back button carry the tab. Nav: Suggestions · Feeds
   · Library (Carried over). Tests: `/library` shows the Queue tab selected; `/library?tab=done` shows Done; clicking
   a tab changes the URL and resets the page; the nav marks Library current on both tabs.
4. **Queue and Done lists.** Queue queries `triage=saved&done=false&sort=triaged` with Save and Done buttons; Done
   queries `done=true&sort=done` with the Done button only (open point 1). Both `undoable`, with snackbar text for
   the new moves ("Removed “t” from the queue", "Marked “t” not done"). Empty texts: Queue "Nothing saved. Save
   articles from Suggestions or Feeds to read them later."; Done "Nothing done yet. Articles you mark done show up
   here." Tests: each tab sends its query; all four states per tab (shared `ArticlesView`, so loading/error once,
   empty text per tab); Done in Queue removes the row and Undo sends `undone`; unsave in Queue, Undo sends `save`;
   undo done in Done, Undo sends `done`.
5. **Docs and check.** `docs/architecture.md` frontend routes (`/library`); `views-and-states.md` Library row
   actions match what shipped; `make check` green.

Resolves nothing open in `Q-`/`D-`. Rating (Library's other row action in views-and-states.md) stays M8.

### Open points
1. **Row actions** (from the ticket). T-028's toggle buttons and undo snackbar fit as they are. Which buttons per
   tab? Options: (a) exactly the ticket's: Queue shows Save (pressed; click = unsave) and Done, Done shows Done
   only (pressed; click = undo done); (b) also Dismiss in Queue and Save in Done (every move the article allows).
   **Recommend:** (a). Dismissing a saved article is the same as unsaving for the queue, and saving from Done
   doesn't change the Done list; Feeds and the article page still offer every move.
2. **Row dates.** Rows show the feed and published date, like everywhere else, while the tabs sort by saved / done
   time, so the order can look unsorted. Options: keep the published date; show "Saved <date>" / "Done <date>"
   instead.
   **Recommend:** keep the published date (no new row variant); revisit if the order confuses.

*Settled 2026-12-22: both as recommended (a): Queue rows show Save and Done, Done rows show Done only; rows keep the published date.*

No architecture exceptions needed.

*Go-ahead 2026-12-22*

## Build log
- **Step 1** (types and reverse moves): red: the reverse-move test failed (`reverseAction` had only save, dismiss
  and done). `RowAction` became `UndoableAction` with `unsave`→`save` and `undone`→`done`; `ListSort` is
  `'priority'` only. The two snackbar texts landed here rather than step 4, because `actionText` is keyed by the
  same type and typecheck needs every key.
- **Step 2** (choosing a row's buttons): red: "a row shows only the buttons asked for" got Save, Dismiss and Done.
  `ArticleActions` takes `actions` (default all three) in place of `showDismiss`; `ArticleList` and `ArticlesView`
  pass it through; the article page passes Save and Done, plus Dismiss on a dismissed article. Its existing tests
  (no Dismiss normally, Dismiss pressed when dismissed) still pass unchanged.
- **Step 3** (Library route and nav): red: all 4 new tests failed (no `/library` route, no Library nav link).
  `routes/library.tsx` validates `tab` (`done` or absent) and `page`. The tabs are MUI `Tab`s made into router
  links with `createLink(Tab)`, the same way `NavLink` wraps MUI `Link`, so they're real links with `role="tab"`.
  Each tab link sets the whole search, which drops `page`.
- **Step 4** (Queue and Done lists): red: all 8 new list tests failed (no list on the page). One `tabs` table in
  `routes/library.tsx` holds each tab's filters, buttons and empty text; `ArticlesView` gets `key={tab}`, so an
  undo snackbar from one tab doesn't carry over to the other. The `actions` prop became `readonly` so the table can
  stay `as const`. Loading is covered by the shared `ArticlesView` tests (Suggestions); Library tests error and both
  empty texts.
- **Step 5** (docs and check): `docs/architecture.md` has no frontend route list (the plan assumed one), so
  `/library` and the tab queries went into the list-endpoint paragraph, which already named Queue and Done.
  `views-and-states.md` Library row actions match what shipped. The frontend skill notes `createLink` for MUI
  components that navigate (`Tab`). `make check` green (167 frontend tests).

## Review
`/multi-review` on PR #28 (bugs, ponytail, spec, frontend).

Fixed:
- **Undo opened its own Undo** (bugs, ponytail; confirmed). With `unsave`/`undone` now in `actionText`, Undo's
  reverse move showed a second snackbar ("Removed … from the queue" after undoing a Save on Suggestions) that
  could bounce forever. `handleAction` takes `undo`, and the reverse move never offers Undo. Red first: the three
  Library undo tests now also check that no alert is left after Undo, and they failed before the fix.
- **Guard comments** (spec): `routes/library.tsx` says why Queue has no Dismiss and Done has no Save, and that
  `undoable` is right only because every button shown takes its row out of the tab.

Dropped:
- **Undo puts the row at the top, not back in place** (frontend, bugs; real). Undo replays `save`/`done`,
  which restamps `triaged_at`/`done_at`. A true restore would change T-027's action semantics in the backend, and
  the effect is mild for one user (the row is still in the list, just on top). Recorded as a `shortcut:` comment
  and raised at the QA gate for the user to decide.
- **`Tabs` announced as a tablist although they are links** (frontend, nit): `role="tab"` needs a `tablist`
  parent (ARIA required context), so MUI's `role="navigation"` override trades one a11y warning for another.
  The tabs show the selected state correctly, so they stay as they are.
- **An error is lost if you switch tabs mid-action** (bugs, low): `key={tab}` unmounts the view, so the error
  is never shown. Actions take milliseconds against a local API; the Feeds/Suggestions page change has the same
  window.
- **"Removed from the queue" could show outside Queue** (bugs, nit): only reachable through the Undo loop, which
  is fixed. Suggestions rows are never saved and Feeds isn't undoable.
- **The article page repeats the default button list** (bugs, nit): spelling out both lists reads more clearly
  than `undefined` for "all".

### Lessons
- Widening a lookup table that a guard reads (`action in actionText`) changes every caller of that guard.
  Grep for the guard when a table grows.
- The undo tests only checked that the row came back, not what the UI showed afterwards. An undo test should
  also check that the snackbar is gone.

## Manual QA
Run from this worktree: `make dev` and `make dev-fe`, at the URLs they print.

### Walkthrough
Run by the user 2026-12-22: all pass. Undo putting the row at the top of the queue is accepted.
1. [x] On Suggestions, click Save on two rows and Done on a third. Expected: each leaves the list with its
   snackbar. Click Undo on the last one: the row comes back and no second snackbar appears.
2. [x] Click Library in the nav. Expected: the nav reads Suggestions · Feeds · Library with Library in bold, the
   Queue tab is selected, and the two saved articles are listed, latest saved first, each with Save (pressed) and
   Done.
3. [x] Click Done on a queued article. Expected: it leaves the Queue with "Marked “<title>” done" and Undo.
4. [x] Click the Done tab. Expected: the URL ends in `?tab=done`, and the article you just finished is listed first
   with only a pressed Done button. Press Back: you're on Queue again.
5. [x] On Queue, click the pressed Save. Expected: the row leaves with "Removed “<title>” from the queue" and Undo;
   Undo brings it back (at the top of the queue: Undo saves it again, so it counts as just saved).

### /qa checks
/qa run 2026-12-22 at cdb74a5: 8 pass. Data: fixtures; 3 saved (one also done), 1 done unsaved, 1 dismissed + done, 24 saved fillers.
1. [x] Queries: the Queue tab's `GET /api/documents` asks for `triage=saved&done=false&sort=triaged`, the Done
   tab's for `done=true&sort=done` with no `triage`. Expected: Queue has no done or unsaved articles; Done has done
   articles whether saved or not, latest done first. (QA: requests `?triage=saved&done=false&sort=triaged&limit=25&offset=0` and `?done=true&sort=done&limit=25&offset=0`; Queue: latest-saved first, the saved+done article absent; Done: the unsaved one (done 12:00), the dismissed one (10:00), the saved one (09:00), in that order; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-5/screens/1-queue.png, /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-5/screens/1-done.png)
2. [x] Empty tabs (fresh DB). Expected: Queue says "Nothing saved. Save articles from Suggestions or Feeds to read
   them later."; Done says "Nothing done yet. Articles you mark done show up here." (QA: both texts shown on a fresh DB; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-5/screens/2-queue-empty.png, /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-5/screens/2-done-empty.png)
3. [x] Undo in Done: click the pressed Done on a Done row. Expected: "Marked “<title>” not done" with Undo; the row
   leaves; Undo brings it back and leaves no snackbar. (QA: "Marked “Inspect AI, An OSS Python Library” not done", row detached; after Undo the row is back and the alert detached)
4. [x] Paging: with more than 25 queued articles, go to page 2, then click the Done tab and back to Queue. Expected:
   `?page=2` while paging; each tab click lands on page 1 (`/library?tab=done`, then `/library`). (QA: `/library?page=2` → `/library?tab=done` → `/library`)
5. [x] Bad URL params: `/library?tab=nope` and `/library?page=abc`. Expected: Queue, page 1. (QA: both show Queue selected and page 1 current, URL normalised to `/library`)
6. [x] API down: stop the API and load `/library`. Expected: the "Couldn't load articles" alert with Retry. (QA: alert and Retry shown; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-5/screens/6-api-down.png)
7. [x] Keyboard: Tab to the tabs and press Enter on Done. Expected: a visible focus ring; Done opens. (QA: Tab goes Suggestions > Feeds > Library > the Queue tab; MUI tabs use arrow keys between tabs, so ArrowRight focuses Done with a grey focus ripple and Enter opens `?tab=done`; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-5/screens/7-focus.png)
8. [x] Layout and console: Library on both tabs at desktop width: tabs under the heading, the selected tab
   underlined, row buttons in one row, no console errors or warnings. (QA: as expected on both tabs; console clean apart from the two 502s check 6 causes on purpose; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-5/screens/8-queue.png, /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-5/screens/8-done.png)

Explainer: ~/explainers/2026-12-22-T-029-library-view.html at 36c4aa4
