---
id: T-029
title: "FE: Library view (Queue, Done)"
milestone: M6
status: todo
blocked_by: [T-027]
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
