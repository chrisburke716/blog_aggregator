---
id: T-053
title: "Feed categories: classify each feed"
milestone: M12
status: todo
blocked_by: []
---

## Goal
Know what kind of source a feed is: personal blog, newspaper/magazine, company/org, or other.

## Scope
- Check the approach on a sample first: about 30 feeds I label by hand, compared with the model's answer.
- Classify followed and candidate feeds (~1,400) with the cheap decision model (D-07), versioned by `prompt_hash` like
  the topic scores; new feeds are classified in the poller.
- Input: feed title, description, site URL, and some recent article titles and authors.
- The category is on the feed API responses, including the graph.

## Out of scope
- Showing it (T-054). Using it to rank or hide anything.

## Open points (settle in /plan-ticket)
1. **Is the home page text needed?** It means a fetch per feed. Lean: only if the sample shows the stored data isn't
   enough.
2. **Where it's stored.** `rating` is per article. Lean: a column on `feed`, plus the prompt hash, and re-run when the
   prompt changes.
3. **Correcting a wrong category by hand.** Lean: wait until wrong ones are annoying.
