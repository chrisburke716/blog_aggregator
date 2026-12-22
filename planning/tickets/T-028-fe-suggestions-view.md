---
id: T-028
title: "FE: Suggestions view and article actions"
milestone: M6
status: done
blocked_by: [T-027]
---

## Goal
Land on the best untriaged articles and clear them with save, dismiss or done.
Views: [views-and-states.md](../views-and-states.md).

## Scope
- Nav becomes Suggestions · Feeds (Library joins with its page in T-029, settled 2026-12-22). `/` is Suggestions: untriaged, not done, sorted by priority (the
  landing change T-022 deferred to M6).
- Row actions: save, dismiss, done in Suggestions and Feeds. Feeds rows show the article's state (saved, done).
- Article page: save and done buttons; on load it records opened (`POST .../opened`).
- Undo after an action that takes a row out of the current view.

## Out of scope
- Library view (T-029). Follow feed (M7: every M6 suggestion is from a followed feed). "Untriaged only" toggle on
  Feeds. Search.

## Open points (settle in /plan-ticket)
- **Unscored articles in Suggestions**: 523 of 1,318 articles are scored (2026-12-21); the rest predate the
  2022-11-01 cutoff or are undated. Recommend Suggestions shows scored articles only; old ones stay in Feeds.
- **Day-one backlog**: ~520 untriaged suggestions, 67 with priority ≥ 0.5. Recommend no bulk dismiss; the score
  sort sinks the rest (views-and-states.md "revisit if it gets noisy").
- **Undo**: recommend a snackbar with "Undo" that runs the reverse move.
- **Where Feeds lives in the URL** once `/` is Suggestions (e.g. `/feeds` for All feeds). Settle with the routes.

## Carried over
- From T-027 review: `POST /api/documents/{id}/{action}` returns a `DocumentSummary`, without the list row's
  `top_topic`. If a row action updates the cached list, merge the response into the existing row rather than
  replacing it, or the topic chip disappears. Invalidating the list instead avoids the issue.

## Plan
Frontend only; the T-027 API already has every filter and action. All user-visible except step 1.

1. **Action hook.** `api/documents.ts`: `useDocumentAction()` posts `/api/documents/{id}/{action}` and on success
   invalidates `documentKeys.all` (list and detail), so the list's `top_topic` comes back from the server
   (Carried over). `reverseAction` maps save→unsave, dismiss→undismiss, done→undone. MSW handlers for the action
   route. Tests: an action refetches the list it changed; a 409 surfaces the server's message as the error.
2. **Routes and nav.** All feeds moves from `/` to `/feeds` (`routes/index.tsx` path, sidebar "All feeds" link,
   remove-feed redirect, "You don't follow this feed" link). New `routes/suggestions.tsx` at `/`: top-level under
   root, no feeds sidebar, `Container maxWidth="md"`, `?page=` in the URL. Nav: Suggestions · Feeds (see open
   point 5). 404 page links back to Suggestions. Tests: `/` renders the Suggestions heading; `/feeds` renders All
   feeds; the nav marks the current one; removing a feed lands on `/feeds`.
3. **Suggestions list.** `ArticlesView` takes the list filters (`feedId`, `sort`, plus `triage`, `done`, `scored`)
   and an `emptyText`, instead of hard-coding the Feeds empty sentence. Suggestions queries
   `triage=new&done=false&scored=true&sort=priority` (open point 1). Tests: the page sends that query; all four
   states, with its own empty text ("Nothing to triage. New articles show up here once they're scored.").
4. **Row actions.** `features/articles/ArticleActions.tsx`: small text buttons Save, Dismiss and Done,
   shown per row in `ArticleList`, labelled per article for screen readers. Each button toggles
   (pressed state from the row's `triage`/`done_at`): Save↔unsave, Dismiss↔undismiss, Done↔undone. Save is
   disabled on a dismissed row (the API has no dismissed→saved move; open point 3). Feeds rows also show a
   "Saved"/"Done"/"Dismissed" state through the pressed buttons (`aria-pressed`). No new dependency (no
   `@mui/icons-material`): text buttons. Tests: each button sends its action for that row; a saved row offers
   unsave, a done row offers undone; save is disabled on a dismissed row; a failed action shows an error.
5. **Undo snackbar.** The view that owns the list (`ArticlesView`) holds the last action in state (separate from
   `open`, per the frontend skill) and shows a Snackbar "Saved “<title>”" with Undo, which runs `reverseAction`.
   Shown only when the action takes the row out of the current view: always in Suggestions (save, dismiss, done
   all leave it), never in Feeds (the row stays and its button now toggles back). Errors show in the same
   Snackbar. Tests: dismissing in Suggestions removes the row and Undo brings it back (sends undismiss); the
   snackbar keeps its text while closing; acting in Feeds shows no undo.
6. **Article page.** `routes/article.tsx`: `ArticleActions` with save and done only (no dismiss). On load it posts
   `opened` once per article: a `useEffect` keyed on the id (syncing the server's opened flag with the page
   being on screen; the move is idempotent, so StrictMode's double run is harmless), errors ignored, no
   invalidation (`opened_at` is never shown). The back link becomes history-back with a Suggestions fallback
   (open point 4). Tests: opening an article posts `opened`; Save and Done send their actions and the buttons
   flip after the refetch; back goes to the previous page, or to Suggestions on a direct visit.
7. **Docs and check.** `docs/architecture.md` frontend routes (`/`, `/feeds`, `/feeds/$feedId`); frontend skill
   gets the undo-snackbar pattern; `make check` green.

Resolves nothing open in `Q-`/`D-` (Q-01/Q-07 already say landing moves to Suggestions after M5).

### Open points
1. **Unscored articles in Suggestions** (from the ticket): 523 of 1,318 are scored; the rest predate the cutoff
   or are undated. Options: scored only; or all untriaged with unscored sorted last.
   **Recommend:** scored only (`scored=true`). Unscored articles are old by construction and stay in Feeds.
2. **Day-one backlog** (from the ticket): ~520 untriaged suggestions, 67 with priority ≥ 0.5. Options: no bulk
   action; a "dismiss all below X" button.
   **Recommend:** no bulk dismiss; the priority sort sinks the rest (views-and-states.md "revisit if noisy").
3. **Feeds row controls.** Feeds shows everything, so a row can already be saved, done or dismissed. Options:
   (a) toggle buttons showing state (Saved ↔ unsave, Done ↔ undone, Dismissed ↔ undismiss), save disabled on a
   dismissed row; (b) state chips plus only the moves still open.
   **Recommend:** (a): one control per state, the state is visible, and undo in Feeds is just clicking again,
   so the snackbar only shows where a row disappears (Suggestions). Dismissed rows aren't dimmed.
4. **Article back link.** The page says "Back to all feeds", but articles now open from Suggestions too.
   Options: history back (fallback Suggestions on a direct visit); always Suggestions; drop the link.
   **Recommend:** "Back", history back, falling back to `/` when there's no in-app history (`useCanGoBack`).
5. **Library in the nav.** Scope says "Suggestions · Feeds · Library", but the Library page is T-029.
   Options: add the nav entry now pointing at a placeholder; add it with T-029.
   **Recommend:** with T-029 (carry it over), so the nav never links to a 404.
6. **Undo** (from the ticket): snackbar with "Undo" running the reverse move. **Recommend:** as in step 5.
7. **Feeds URL** (from the ticket): **Recommend:** `/feeds` for All feeds, `/feeds/$feedId` unchanged, so old
   per-feed links still work; only bookmarks of `/` change meaning.

*Settled 2026-12-22: all seven as recommended.*

No architecture exceptions needed.

*Go-ahead 2026-12-22*

## Build log
- **Step 1** (action hook): red: 3 tests failed on the missing `useDocumentAction`/`reverseAction` exports. Green
  after adding them; errors use the 409's string `detail` as the message (`ensureOk` would quote it). Default MSW
  handler for `POST /api/documents/:id/:action`.
- **Step 2** (routes and nav): red: the new shell tests and every `/feeds` test failed (no route there). Moved
  `routes/index.tsx` to `routes/allFeeds.tsx` (`allFeedsRoute`, path `/feeds`); Suggestions is a top-level route
  at `/` (heading only until step 3). The root test now goes through `renderRoute`. The article back link stays
  `/` until step 6.
- **Step 3** (Suggestions list): red: 5 Suggestions tests failed (heading only, no list). `ArticlesView` now takes
  `filters` (any list query minus paging) and `emptyText`; Feeds pages pass `{ feed_id, sort }` and keep their
  Refresh sentence.
- **Step 4** (row actions): red: `ArticleActions.test.tsx` failed to import, and the Suggestions and Feeds action
  tests found no action group. `ArticleActions` uses MUI `ToggleButton`s (`aria-pressed`) in a group named
  "Actions for <title>"; every `ArticleList` row shows them. While an action runs, all rows' buttons are disabled,
  so a second click can't drop the first call's callbacks. Test helper `test/fakeDocumentsApi.ts`: an MSW API
  that applies moves and honours the `triage`/`done` filters (its own file: `handlers.ts` importing `server`
  would be a cycle).
- **Step 5** (undo snackbar): built with step 4 (same tests run red). `ArticlesView` splits into the outer view
  (mutation, notice state, `ActionSnackbar`) and an inner `ListBody` with the four-state early returns, so the
  Snackbar and its Undo survive dismissing the last row. `undoable` is set by Suggestions only. Deviation: with
  Undo in the Alert's action slot MUI renders no close button, so the undo notice closes by Escape or its
  6 s timeout; error notices keep the close button.
- **Step 6** (article page): red: 6 tests failed (no actions, no `opened` post, "Back to all feeds" link). Added
  `useMarkOpened` (a mutation with no invalidation) so the effect doesn't call the client directly; it fires once
  the article has loaded, so a 404 isn't marked. The Back link keeps `href="/"` (new tab, direct visit) and
  calls `history.back()` when `useCanGoBack` says there is in-app history. Action errors show as an inline Alert.
- **Step 7** (docs and check): `docs/architecture.md` doesn't list frontend routes (it points at the frontend
  skill), so the page list went into the skill's layout block instead, with the undo-snackbar pattern under
  "Data fetching". `make check` green (backend + 149 frontend tests).

## Review
`/multi-review` of PR #27 (bugs, ponytail, spec, frontend). Each fix got a failing test first.

Fixed:
- Undo wasn't locked: a double click sent the reverse move twice (a false 409 error), and Undo during another
  row's action dropped that action's callbacks. Undo is disabled while an action runs and runs once per notice.
  _[bugs, ponytail, frontend]_
- A click anywhere on the page closed the Undo snackbar (`clickaway`). Now ignored. _[bugs, frontend]_
- A second notice didn't restart the hide timer (MUI restarts it only when `open` changes). The Snackbar is
  keyed per notice. _[bugs]_
- Triaging the only row on the last page left "past the end of the list". Any page past the end now redirects
  (`<Navigate replace>`) to the new last page; this replaces the "Go to the first page" link on Feeds lists too.
  _[bugs, ponytail, frontend]_
- Rows of the previous page kept working buttons while the next page loaded. Disabled during placeholder data.
  _[bugs]_
- Sighted users couldn't see which nav link was current (only `aria-current`). The theme bolds it. _[frontend]_
- Undo hid after 6 s, too fast to reach by keyboard. Undo notices stay 10 s (MUI also pauses on hover and
  focus). _[frontend]_
- Disabled Save on a dismissed row gave no reason: `title="Undismiss first"`. _[frontend]_
- A dismissed article's page had Save disabled and no way to undismiss. Deviation from step 6 ("no dismiss"):
  the page shows Dismiss (pressed) only for a dismissed article. _[bugs, ponytail]_
- Ctrl/Cmd-click on Back was swallowed by the history-back handler. Modified clicks go to the browser.
  _[frontend]_
- Guard comment on disabling every row's buttons while one action runs. _[spec]_

Dropped:
- `useDocumentAction` formats its own error instead of `ensureOk` (nit). Kept on purpose: it shows the API's
  409 sentence ("Can't save a dismissed article") without the status prefix. _[frontend]_

### Lessons
- The MUI Snackbar quirks (clickaway, timer only on `open`, no close button with an `action`) all came out of
  review. They're now in the frontend skill's undo pattern; the next snackbar should start from it.
- A list whose rows disappear on action needs the "last row of the last page" case in the plan's tests. Add it to
  the plan template's list views checklist next time a ticket removes rows.

## Manual QA
Run from this worktree: `make dev` and `make dev-fe`, at the URLs they print.

### Walkthrough
1. [x] Open the app's root URL. Expected: the nav reads Suggestions · Feeds with Suggestions in bold, and the page
   lists scored, untriaged articles, highest priority first, each row with Save, Dismiss and Done buttons.
2. [x] Click Dismiss on the top row. Expected: the row leaves the list and a snackbar says Dismissed “<title>”
   with Undo. Click Undo: the row comes back in its place.
3. [x] Click Save on a row, then Feeds in the nav. Expected: the URL is `/feeds`, All feeds lists every article,
   and the saved article's Save button shows pressed. Clicking it again unsaves it, with no snackbar.
4. [x] Back on Suggestions, open an article's title. Expected: the article page has Save and Done (no Dismiss).
   Click Done: the button shows pressed. Click Back: you return to Suggestions, and that article is gone from
   the list.

### /qa checks
/qa run 2026-12-22 at 53e57cc: 9 pass, 1 needs you. Data: fixtures + 18 filler copies, priorities set by SQL (26 suggestions, 2 unscored, 1 done).
1. [x] Suggestions query: the page's `GET /api/documents` asks for `triage=new&done=false&scored=true&sort=priority`
   (browser network log). Expected: no unscored or already-done article in the list. (QA: request `?triage=new&done=false&scored=true&sort=priority&limit=25&offset=0`; 25 rows, top "A Field Guide to Evals" at 0.89; the done and the 2 unscored articles absent)
2. [x] Empty Suggestions (fixture DB with every article dismissed or done). Expected: "Nothing to triage. New
   articles show up here once they're scored." with no Refresh hint. (QA: every article dismissed → "Nothing to triage…" shown, no "Press Refresh")
3. [x] Snackbar stays put: after Dismiss, click on the page heading. Expected: the snackbar is still there; it
   hides by itself after about 10 s; Escape closes it at once. (QA: "Dismissed “A Field Guide to Evals” Undo" still visible after clicking the h1; auto-hid at ≈10.2 s; Escape closed it at once)
4. [x] Undo after the last row: on the last Suggestions page with one row, dismiss it. Expected: the page moves to
   the new last page (or the empty sentence), the snackbar still shows, and Undo brings the article back. (QA: `/?page=2` had 1 row; dismissing it moved to `/` with 25 rows and the snackbar still up; Undo set triage back to `new` and pagination returned)
5. [x] Dismissed row in Feeds: dismiss a row from Feeds. Expected: Dismiss shows pressed, Save greyed out with the
   tooltip "Undismiss first"; clicking Dismiss again undismisses it. (QA: Dismiss pressed, Save disabled with title "Undismiss first", no undo snackbar; second click unpressed it)
6. [x] Dismissed article page: open a dismissed article. Expected: Dismiss shows (pressed) next to Save and Done. (QA: dismissed article shows Save, Dismiss (aria-pressed=true), Done; a new article shows Save, Done)
7. [x] Opened flag: open an article, then check its row in the QA DB (`opened_at` isn't in the API). Expected:
   `opened_at` is set; opening it again keeps the first value. (QA: `opened_at` 2026-12-22 15:49:20.137883 after opening; unchanged after a reload a second later)
8. [x] Back on a direct visit: open `/articles/<id>` in a fresh tab and click Back. Expected: lands on Suggestions. (QA: fresh tab `/articles/5` → Back → `/`; opened from `/feeds` → Back → `/feeds`)
9. [x] Old links: `/feeds/<id>` still opens that feed; an unknown path shows "Page not found" with "Back to
   suggestions"; `/feeds?page=999` redirects to the last page. (QA: `/feeds/1` h1 "Hamel's Blog (descriptions)"; `/nope` → "Back to suggestions" href `/`; `/feeds?page=999` → `?page=2`, 4 rows)
10. [x] Layout and console: Suggestions, All feeds and an article at desktop width, no row button wrapping awkwardly,
    the pressed toggle visibly different, the current nav link bold, no console errors or warnings. (QA, user confirmed 2026-12-22: no console errors or warnings; current nav link weight 700 vs 400; buttons sit in one row; the pressed toggle is light grey (rgba 0,0,0,.12) with darker text, readable, user OK with it; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-4/screens/10-feeds-pressed.png, /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-4/screens/10-suggestions.png, /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-4/screens/10-article.png)

Explainer: ~/explainers/2026-12-22-T-028-suggestions-view.html at 4293dc9
