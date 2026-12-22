---
id: T-028
title: "FE: Suggestions view and article actions"
milestone: M6
status: todo
blocked_by: [T-027]
---

## Goal
Land on the best untriaged articles and clear them with save, dismiss or done.
Views: [views-and-states.md](../views-and-states.md).

## Scope
- Nav becomes Suggestions · Feeds · Library. `/` is Suggestions: untriaged, not done, sorted by priority (the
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
