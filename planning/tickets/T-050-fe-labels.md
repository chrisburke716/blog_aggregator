---
id: T-050
title: "FE: label an article's topics"
milestone: M8
status: todo
blocked_by: [T-049]
---

## Goal
Label an article in as few clicks as possible while reading: 1 click to confirm a topic or mark it wrong, 2-3 to
add another label.

## Scope
- On the article page, next to the topic scores: confirm or reject each topic, showing which I've chosen; clicking
  again clears it.
- Add a label: pick from existing topics and labels I've used, or type a new one.
- The LLM's scores stay visible and unchanged.

## Out of scope
- Labelling from the list rows. Managing labels (rename, merge, delete everywhere).

## Open points (settle in /plan-ticket)
1. **What confirm and reject look like.** The score chips are read-only today. Offer a throwaway HTML mock on real
   articles at the plan gate.
2. **Topics with a low score.** Every topic's score shows on the page, most of them near 0. Lean: all can be
   confirmed or rejected, with no extra emphasis on the low ones.

## Carried over
- From T-049: `labels[].key` equals `scores[].topic` for a scored topic. Send the key back as `label` to confirm
  (`applies: true`), reject (`false`) or clear (`null`). `GET /api/labels` is the picker's list, topics first.
- From T-049's review: after a change, refetch the article instead of caching the PUT's response (quick clicks can
  answer out of order), and refresh the picker's own query key, or a new label won't show in it. `test/handlers.ts` has no
  handlers for the two new endpoints yet.
