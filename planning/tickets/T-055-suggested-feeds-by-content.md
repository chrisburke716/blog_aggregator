---
id: T-055
title: "Suggested feeds: rank by what they publish"
milestone: M12
status: todo
blocked_by: []
---

## Goal
Bring relevant suggested feeds to the top based on their articles' scores, not only on how often they're linked.

## Scope
- Count each candidate feed's articles scoring 0.8 or more, and use it in the order of `GET /api/feeds/candidates`
  (today: saved articles, then how many followed feeds cite it).
- Show the count in the sidebar row, so the order makes sense.

## Constraints
- From the dev DB on 2026-12-30: of 1,384 candidate feeds, 124 have at least one such article and 11 have three or
  more. A candidate only has its linked articles, so counts are small and many feeds tie.

## Out of scope
- Ranking by a personal profile or quality ratings (M9). Declining a suggested feed (Q-11). Fetching more of a
  candidate's articles before I follow it (T-056).

## Open points (settle in /plan-ticket)
1. **Order.** Lean: saved first (my own signal), then high-scoring articles, then cited by.
2. **Highlighting on the graph too?** Lean: not here; T-054 already changes the node colors.
