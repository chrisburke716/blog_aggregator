---
id: T-049
title: "Labels: my own topic ratings (backend)"
milestone: M8
status: todo
blocked_by: []
---

## Goal
Store my view of an article's topics next to the LLM's: confirm a topic, mark it wrong, or add a label of my own.
Data only, for M9: nothing here changes priority or the scores shown (decision 2027-01-01).

## Scope
- First, keep the raters apart: `RatingRepo.latest` and `latest_by_document` ignore `rater`, so a user rating would
  replace the LLM score in the list and on the article page. Make them LLM-only, with a test for each.
- A label is a `rating` row with rater=`user`: score 1 for "this topic applies", 0 for "wrong topic".
- API to set and clear a label on an article, and to list the labels I've used (for the picker in T-050).
- The article detail returns my labels separately from the LLM scores.
- New labels are matched to existing ones ignoring case and extra spaces, so near-duplicates don't pile up.

## Out of scope
- The UI (T-050). Labels affecting priority. Filtering by label (T-057). Promoting a label to a scored topic: done
  by hand in `relevance.toml`.

## Open points (settle in /plan-ticket)
1. **How a new label is named in `dimension`.** LLM topics use `relevance:<key>`. Lean: the same form with a slug of
   the label, so its ratings line up if it later becomes a topic. Then the display name needs a home, or is
   derived from the slug.
2. **Clearing a label.** `rating` keeps history for re-scores. Lean: delete my row, since undoing a click isn't
   worth keeping.
3. **Renaming or merging labels.** Lean: not now.
