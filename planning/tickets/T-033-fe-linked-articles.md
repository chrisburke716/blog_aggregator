---
id: T-033
title: "FE: linked articles, suggested feeds, follow"
milestone: M7
status: todo
blocked_by: [T-032]
---

## Goal
See linked articles in Suggestions, see where they came from, and follow the feeds worth following.

## Scope
- Suggestion rows from a feed you don't follow show it (e.g. "via <feed> · not followed").
- Article page: a "Linked articles" section at the bottom, and a "Linked from" line on linked articles.
- Suggested feeds: a section in the Feeds sidebar (candidate feeds sorted by saved articles, with counts).
  Each opens the existing per-feed page (`/feeds/$feedId`), which shows a Follow button instead of Remove.
- Follow moves the feed into the followed list and refreshes its articles.

## Out of scope
- Graph view (T-034). Declining a suggested feed (Q-11, deferred).
