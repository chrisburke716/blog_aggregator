---
id: T-057
title: "Filter Suggestions and Library by topic"
milestone: M13
status: todo
blocked_by: []
---

## Goal
Show only articles on one topic, for example "LLM evals", in Suggestions and Library.

## Scope
- Backend: a `topic` filter on `GET /api/documents`: the article's latest LLM score for that topic is 0.8 or more. It
  combines with the other filters, and paging and totals stay right.
- Frontend: a topic control on Suggestions and Library (both tabs). The choice is in the URL, and changing it goes back
  to page 1.
- An empty state that says the filter is why nothing shows.

## Constraints
- `rating` keeps history, so the filter must use the latest score, not any past one. It must also be the LLM's: if
  T-049 has merged, a user rating mustn't count.

## Open points (settle in /plan-ticket)
1. **One topic or several at once?** Lean: one.
2. **My own labels as filters too?** Depends on T-049. Lean: leave out, then add if I use labels enough to want it.
3. **All feeds and feed pages too?** My notes name only Suggestions and Library. Lean: those two.
