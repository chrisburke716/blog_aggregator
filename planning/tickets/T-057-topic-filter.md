---
id: T-057
title: "Filter Suggestions and Library by topic"
milestone: M13
status: todo
blocked_by: [T-049]
---

## Goal
Show only articles on one topic, for example "LLM evals", in Suggestions and Library.

## Scope
- Backend: a `topic` filter on `GET /api/documents`: the article's latest LLM score for that topic is 0.8 or more, or
  I labelled it (open point 2 says what happens when the two disagree). It combines with the other filters, and paging and
  totals stay right.
- My own labels can be chosen too, not only the scored topics.
- Frontend: a topic control on Suggestions and Library (both tabs). The choice is in the URL, and changing it goes back
  to page 1.
- An empty state that says the filter is why nothing shows.

## Constraints
- `rating` keeps history, so the filter must use the latest rating from each rater, not any past one.

## Open points (settle in /plan-ticket)
1. **One topic or several at once?** Lean: one.
2. **When the LLM and I disagree.** *Settled 2027-01-01:* my labels count in the filter, and mine wins where I gave
   one. LLM high, I said "wrong topic": hidden. LLM low, I confirmed: shown. No label from me: the LLM score
   decides. Only the filter does this: the scores shown, priority and the order stay the LLM's.
3. **All feeds and feed pages too?** My notes name only Suggestions and Library. Lean: those two.
