---
id: T-022
title: "FE: show relevance scores, sort by priority"
milestone: M5
status: todo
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
