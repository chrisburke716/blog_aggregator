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
Frontend only: T-021's API already has `priority` on every list item, `scores` on the article, and
`sort=priority` (unscored last). User-visible: a sort toggle, a priority chip in the list, and topic scores on
the article page. No `Q-`/`D-` questions resolved; no architecture exceptions needed.

1. **Sort in the URL** (`routes/feeds.tsx`, `routes/index.tsx`, `routes/feed.tsx`,
   `features/articles/ArticlesView.tsx`, new `features/articles/SortToggle.tsx`). `validatePageSearch` becomes
   `validateListSearch`: `{ page?, sort?: 'priority' }`, anything else is Newest (the bare URL). An MUI
   `ToggleButtonGroup` "Newest | Top" in each page header; `ArticlesView` passes `sort` to `useDocuments`.
   Tests: `/?sort=priority` requests `sort=priority` and shows Top pressed; clicking Top goes to
   `?sort=priority` and back to page 1; clicking Newest drops `sort` from the URL; `?sort=bogus` is Newest;
   the same on a feed page; Refresh goes to page 1 and keeps the sort; a sidebar feed link from a Top page
   keeps Top (open point 3).
2. **Priority chip in the list** (`features/articles/ArticleList.tsx`, `format.ts`: `formatScore`). A small
   outlined chip after the feed and date line, only when `priority` isn't null. Tests: a scored article shows
   its priority; an unscored one shows no chip; `formatScore` formats 0, 0.855 and 1.
3. **Topic scores on the article page** (`routes/article.tsx`). Under the byline, one line of
   "Topic name score" chips in the API's order (topic-file order), hidden when `scores` is empty. Tests: an
   article with scores shows each topic's name and score; one without shows none.
4. **Verify**: `make check`, and the list and article page in the browser against the worktree DB (real
   scores).

### Open points
1. **What the list chip shows.** (a) The priority alone ("0.86"), with the per-topic breakdown on the article
   page: frontend only. (b) The top topic's name and score ("LLM evals 0.86"): needs a backend change (a
   `top_topic` field on list items, batch-loaded from `rating`).
   **Recommend:** (a). T-023 makes priority a combination (topic relevance demoted by criteria scores) and
   says "the list indicator reflects the combined priority", so a topic + score chip would stop matching the
   sort order. The look is a needs-you item in `/qa`.
2. **Number format.** "0.86" or "86%"? The scores are probabilities, but "86%" reads like "86% relevant".
   **Recommend:** two decimals, "0.86", in the list and on the article page.
3. **Sort when switching feeds.** Should a sidebar feed link keep `?sort=priority`?
   **Recommend:** yes: the sort is a reading mode, not a per-feed setting. The page number is dropped as today.
4. **Default sort.** **Recommend:** Newest stays the default (the bare URL) until M6's Suggestions view lands
   on Top, as the ticket says.
