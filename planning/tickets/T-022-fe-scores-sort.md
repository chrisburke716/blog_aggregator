---
id: T-022
title: "FE: show relevance scores, sort by priority"
milestone: M5
status: in-progress
blocked_by: [T-021]
---

## Goal
See the T-021 signal in the app and use it to pick what to read.

## Scope
- Article list: a small priority indicator per article; per-topic scores on hover or on the article page.
- A sort toggle on the article list, Newest | Top, kept in the URL (`?sort=priority`), on All feeds and per-feed pages.
- Unscored articles: shown, sorted last under Top, no indicator.

## Out of scope
- Topic filter (later, if per-topic browsing turns out useful). Suggestions view and landing change (M6).

## Open points (settle in /plan-ticket)
- **How to show a score**: number, bar, or colored chip? Recommend a chip with the top topic's name and score;
  needs-you in `/qa` for the look.
- **Default sort**: recommend Newest stays the default until the Suggestions view (M6) lands on Top.

## Plan
T-021's API already has `priority` on every list item, `scores` on the article, and `sort=priority` (unscored
last). This ticket adds the top topic to list items (open point 1) and the UI. User-visible: a sort toggle, a
top-topic chip in the list, and topic scores on the article page. No `Q-`/`D-` questions resolved; no
architecture exceptions needed.

1. **`top_topic` on list items** (`repos/rating.py`, `services/document.py`, `api/schemas/document.py`,
   `api/routers/documents.py`, `make gen-api`). `RatingRepo.latest_for(document_ids, dimensions)`: one query
   for a page's latest ratings. `DocumentService.list_documents` also returns `top_topics: dict[int,
   TopicScore]`: per document, the current topic with the highest latest score (ties: topic-file order). The
   router sets `DocumentSummary.top_topic: TopicScore | None` (null for unscored articles; always null on the
   article detail, which has `scores`). Tests: repo: returns only the asked documents and dimensions, newest
   row per pair; service: the top topic is the highest-scoring current topic, a tie goes to the earlier topic,
   a removed topic's old rating is ignored, an unscored document has none; API: `GET /api/documents` items
   carry `top_topic` with name and score, null when unscored.
2. **Sort in the URL** (`routes/feeds.tsx`, `routes/index.tsx`, `routes/feed.tsx`,
   `features/articles/ArticlesView.tsx`, new `features/articles/SortToggle.tsx`). `validatePageSearch` becomes
   `validateListSearch`: `{ page?, sort?: 'priority' }`, anything else is Newest (the bare URL). An MUI
   `ToggleButtonGroup` "Newest | Top" in each page header; `ArticlesView` passes `sort` to `useDocuments`.
   Tests: `/?sort=priority` requests `sort=priority` and shows Top pressed; clicking Top goes to
   `?sort=priority` and back to page 1; clicking Newest drops `sort` from the URL; `?sort=bogus` is Newest;
   the same on a feed page; Refresh goes to page 1 and keeps the sort; a sidebar feed link from a Top page
   keeps Top.
3. **Top-topic chip in the list** (`features/articles/ArticleList.tsx`, `format.ts`: `formatScore`). A small
   outlined chip "LLM evals 0.86" after the feed and date line, only when `top_topic` isn't null. Tests: a
   scored article shows its top topic's name and score; an unscored one shows no chip; `formatScore` gives
   "0.00", "0.86" (for 0.855) and "1.00".
4. **Topic scores on the article page** (`routes/article.tsx`). Under the byline, one line of
   "Topic name 0.86" chips in the API's order (topic-file order), hidden when `scores` is empty. Tests: an
   article with scores shows each topic's name and score; one without shows none.
5. **Verify**: `make check`, and the list and article page in the browser against the worktree DB (real
   scores).

### Open points
1. **What the list chip shows.** (a) The priority alone ("0.86"), per-topic breakdown on the article page:
   frontend only. (b) The top topic's name and score ("LLM evals 0.86"): needs a `top_topic` field on list items.
   *Settled 2026-12-21: (b). Knowing which topic an article matches is worth the API change; T-023's
   requirements (the chip showing combined priority) will be revisited there.* Design in step 1.
2. **Number format.** "0.86" or "86%"?
   *Settled 2026-12-21: two decimals, "0.86", in the list and on the article page.*
3. **Sort when switching feeds.** Should a sidebar feed link keep `?sort=priority`?
   *Settled 2026-12-21: yes, the sort is a reading mode, not a per-feed setting. The page number is dropped as today.*
4. **Default sort.**
   *Settled 2026-12-21: Newest stays the default (the bare URL) until M6's Suggestions view lands on Top.*

*Go-ahead 2026-12-21*

## Build log
**Step 1** (top_topic). Red: the repo test failed on the unknown `document_ids` argument, the service test on
the missing `DocumentList.top_topics`, the API test on the missing `top_topic` key. Deviation: rather than a new
`latest_for`, `RatingRepo.latest_by_document` takes an optional `document_ids` (one method, scoring keeps
using it unfiltered). `topic_scores` and the top topic share one `_scores` helper. The generated TS type has
`top_topic?:` (optional, like any defaulted field); the frontend treats missing and null alike.

**Step 2** (sort in the URL). Red: the six sort tests failed on the missing Top/Newest buttons, the unsent
`sort` param and the dropped `sort` on paging and Refresh; the sidebar test first failed for the wrong reason
(it read the nav before it rendered), fixed to wait for it, then failed on the hrefs. `SortToggle` is
presentational (value + onChange), and each page wires it to `navigate`; MUI's null on re-clicking the pressed
button is ignored, so one option is always pressed.

**Step 3** (top-topic chip). Red: `formatScore` was not a function, and the list item had no "LLM evals 0.86".
`formatScore` uses `Intl.NumberFormat` (same locale as `formatDate`): `toFixed(2)` turns 0.855 into "0.85"
because the float is just below it.

**Step 4** (topic scores on the article page). Red: no "LLM evals 0.86" / "Databases 0.10" labels. One row of
outlined chips under the byline, wrapping, hidden when `scores` is empty.

**Step 5** (verify). `make check` green. Against the worktree DB (1563 ratings, 521 scored articles),
`GET /api/documents?sort=priority` returns top topics that match each item's priority ("LLM evals 1.0"), and
unscored items have `top_topic: null`. An article scored 0 on every topic still gets a "… 0.00" chip, which is
correct but may read as noise: a needs-you look in `/qa`. The browser check is left to `/qa` (headless) and the
walkthrough.

## Review
`/multi-review` (bugs, ponytail, spec, frontend): nothing to fix before merge.

Fixed:
- `top_topic` moved off `DocumentSummary` into a list-only `DocumentListItem`, so the article detail no longer
  carries an always-null field (bugs). The API test asserts the detail has none.
- `formatScore` pinned to `en-US`: with the system locale, a de/fr machine prints "0,86" and the tests fail
  (bugs). The decision was "0.86" anyway.
- The sort type comes from the generated `Schemas['DocumentSort']` (`ListSort` in `api/documents.ts`) instead
  of `'priority'` typed by hand in four places (frontend).
- The list's feed/date/chip row wraps, so a long feed title doesn't squeeze the chip (frontend).
- Chips get a `title` saying what the number is ("Top topic and its relevance score") (frontend).

Dropped:
- Chip vs Top order after a topics-file edit (bugs, ponytail, spec): `priority` is stored and only refreshed by
  the scoring pass, while `top_topic` is computed per request, so after removing a topic they disagree until the
  next pass. This predates the change (T-021's stored priority); the ticket that revisits the chip (T-023) gets
  it as a carried-over note.
- The header "Feeds" link drops Top (ponytail): the article page's URL has no sort to carry, so keeping it would
  mean threading `sort` through article links. Back keeps it. Accepted as a known limit.

### Lessons
- A field on a shared base schema leaks to every subclass response; ask "which endpoints fill this?" before
  adding to `DocumentSummary`.
- `Intl` with an `undefined` locale makes tests machine-dependent; pin the locale for any format a decision
  fixes.
- The `code-review` reviewer hung on `gh pr diff` behind a hook; giving reviewers `git diff main...<branch>`
  directly would avoid it.

## Manual QA
Run from this worktree: `make dev` + `make dev-fe` (API :8002, app :5175). The worktree DB has real scores.

### Walkthrough
1. [x] Open the app. → All feeds, newest first, with "Newest" pressed in the Newest | Top toggle next to Refresh.
   Scored articles show a small outlined chip after the feed and date, like "LLM evals 0.86"; old (pre-cutoff)
   articles have none.
2. [x] Click **Top**. → The URL gains `?sort=priority`, and the list reorders: the chips' scores go down the
   page, eval and agent posts first, and unscored articles come last.
3. [x] Click a feed in the sidebar. → The feed page opens still sorted by Top (`/feeds/N?sort=priority`), with
   Top pressed.
4. [x] Open one of the top articles. → Under the byline, one chip per topic ("agent building 0.92",
   "LLM evals 1.00", "agentic SDLC 0.30"). Hovering a chip says it is a relevance score.
5. [x] Back, then click **Newest**. → The URL loses `sort`, and the list is newest first again.

### /qa checks
/qa run 2026-12-21 at 97b4cf9 (fixture feeds, hand-inserted ratings for 8 articles incl. one all-zero, 50 filler articles for paging, one feed renamed to a long title):
1. [x] `GET /api/documents?sort=priority`: each scored item's `top_topic` has topic, name, score, model and
   `scored_at`, and its score equals the item's `priority`; unscored items have `top_topic: null`. (QA: 200; 8 scored items, e.g. `llm_evals`/"LLM evals"/0.97/gpt-6-luna/`2026-12-21T10:00:00Z`, score == priority on all; a 0.7/0.7 tie went to LLM evals (earlier topic); the 3 unscored have `top_topic: null` and sort last)
2. [x] `GET /api/documents/<scored id>` has `scores` and no `top_topic` key. (QA: 200; `top_topic` absent; scores agent building 0.8, LLM evals 0.86, agentic SDLC 0.16)
3. [x] `/?sort=bogus` shows Newest pressed and the list newest first; `/?page=2&sort=priority`, then clicking
   page 3, keeps `sort=priority`. (QA: Newest aria-pressed=true, first item "A Field Guide to Evals" (newest); page 3 URL `?page=3&sort=priority`; 3-bogus.png, 3-page3.png)
4. [x] Top on page 2 goes to page 1 (`/?sort=priority`, no `page`). (QA: URL `?sort=priority`, first item "LLM evals 0.97"; 4-top.png)
5. [x] Refresh on a Top page keeps `sort=priority` and goes to page 1. (QA: from `?page=2&sort=priority` to `?sort=priority`; 5-refresh.png)
6. [x] Layout: the toggle sits beside Refresh (and beside Remove feed on a feed page) without wrapping at a
   desktop width; a list row with a long feed title wraps the chip under it rather than overflowing. Screenshots. (QA: toggle and Refresh share y=96; on the feed page toggle, Remove feed, Refresh share a row beside a 3-line title; the 77-char feed title row at 1280px fits the chip on the same line inside the row (chip right edge 1092 < row 1216), so wrapping wasn't needed; 6-list-top.png, 6-feed-top.png)
7. [x] An article scored 0 on every topic shows a "… 0.00" chip in the list. (needs you: is a 0.00 chip useful or
   noise? It shows "agent building 0.00" (ties at 0 go to the first topic); /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-2/screens/7-zero-chip.png)
   Settled by the user 2026-12-21: keep the 0.00 chip; it tells a scored-zero article apart from an unscored one.
8. [x] No console errors or warnings on the list (both sorts), a feed page and an article page. (QA: console clean across all pages, incl. the keyboard run; article chips "agent building 0.80", "LLM evals 0.86", "agentic SDLC 0.16" under the byline; 8-article.png, 8-list-newest.png)
9. [x] Keyboard: Tab reaches the toggle, arrow/Enter/Space switch it, and focus is visible. (QA: MUI 9 makes the group one tab stop (Newest tabIndex 0, Top -1): Tab lands on the pressed option, ArrowRight moves to Top, Enter sets `?sort=priority`, ArrowLeft + Space back to the bare URL; focus shows as MUI's pulsing ripple on the focused option; 9-focus-newest.png, 9-focus-top.png)

Explainer: ~/explainers/2026-12-21-T-022-scores-sort.html at e111a39
