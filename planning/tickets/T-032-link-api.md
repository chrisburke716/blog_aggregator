---
id: T-032
title: "API: links on articles, candidate feeds, suggestions from links"
milestone: M7
status: todo
blocked_by: []
---

## Goal
Expose linked articles and candidate feeds to the frontend.

## Scope
- `GET /api/documents/{id}` gains `links` (articles this one links to) and `linked_from` (articles linking to
  it), each as `DocumentSummary` with its feed. Only resolved article links.
- `DocumentSummary` carries its feed's status, so the UI can mark a suggestion from a feed you don't follow.
- Article list: Suggestions and Library include linked articles; All feeds (`/feeds`) shows followed feeds
  only (changes T-010's rule, which hides only removed feeds). A candidate feed's page lists its articles.
- Candidate feeds: `GET /api/feeds?status=candidate` (or a sibling route), each with counts: articles, saved,
  and distinct followed feeds citing it. Sorted by saved, then citations. `GET /api/feeds/{id}` works for a
  candidate feed so its page can load.
- Follow: the existing `POST /api/feeds` with the candidate's URL (already flips `candidate` to `active`).

## Out of scope
- Graph endpoint (T-034). Declining a candidate feed (Q-11, deferred).

## Carried over
From T-031 (merged 2026-12-23):
- Linked articles (`source=link`, in `candidate` feeds) currently show in All feeds and its total: this
  ticket's "All feeds shows followed feeds only" removes them (settled in T-031's open point 4).
- `document_link` rows: `status=article` with `target_document_id` are the edges for `links` (by
  `from_document_id`) and `linked_from` (by `target_document_id`, indexed). Other statuses are never shown.
- A candidate feed has `title` and `site_url` from its feed, but `last_fetched_at` null (never polled).

