---
id: T-023
title: "Criteria scores (self-promotion, sensationalism) in priority"
milestone: M5
status: todo
blocked_by: [T-021]
---

## Goal
Push down articles that are relevant but low quality, using cheap per-criterion judges on the T-021 plumbing.

## Scope
- New dimensions: `self_promotion` (selling something, product pitch) and `sensationalism`. One prompt file each,
  scored automatically on new articles like topics.
- Priority combines relevance and criteria in one service function (fixed formula, no weights config).
- Backfill stays opt-in per dimension (T-021 command); criteria are cheap, so backfilling them is the expected use.
- FE: criteria scores on the article page; the list indicator reflects the combined priority (T-022).

## Carried over
- From T-022: the article list chip shows the top topic's name and score (`top_topic`), not the priority. Once priority combines criteria scores, the chip no longer matches the Top sort order; decide here what the list shows.
- From T-022 review: `top_topic` is computed per request from the current topics, but `priority` is stored and only refreshed by the scoring pass, so after a topics-file edit the chip and the Top order disagree until the next pass. Recompute priority at startup (or when the topics change) if the combined priority keeps a stored column.

## Out of scope
- More criteria until these two have run for a while. Personalized relevance (after M8).

## Open points (settle in /plan-ticket)
- **Formula**: recommend priority = max topic relevance minus a penalty only when a criterion is clearly high
  (e.g. above the scale's midpoint), so criteria demote rather than rank.
- **Scope of scoring**: every article, or only articles above a relevance threshold? Recommend every article
  while the cheap tier makes it trivial; revisit if cost shows up.
