---
id: T-033
title: "FE: linked articles, suggested feeds, follow"
milestone: M7
status: todo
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
