---
id: T-030
title: "Spike: link volume and LLM cost of linked articles"
milestone: M7
status: todo
blocked_by: []
---

## Goal
Measure what first-order links would bring in before building link resolution (T-031), so the backfill scope
is chosen from data: how many linked articles, and what scoring and summaries would cost for them.

## Scope
- A throwaway script (not app code) over a copy of the real `data/app.db`: extract `<a href>` links from
  articles of followed feeds published on or after 2022-11-01. Count links per article, distinct URLs, distinct
  external sites, and how many point to articles we already have.
- Resolve a sample of distinct external URLs with T-031's rule: the page advertises a feed
  (`<link rel="alternate">`), trafilatura extracts 150+ words, the domain isn't on the skip list. Record the hit
  rate, and which domains a skip list should hold.
- Extrapolate: linked articles for (a) all post-cutoff articles, (b) the last 12 months, (c) going forward only
  (per month, from the last 3 months' rate). Also fetches needed and rough run time.
- Cost per option: relevance scoring (Decisions API `gpt-6-luna`, ~2k tokens per article, T-021) and summaries
  (T-024) on `gpt-6-luna` and `gpt-6-terra`, from measured text lengths. Look up current prices.

## Out of scope
- Any app code, migration or stored data. The script and its numbers live in this ticket's findings.

## Output
A `## Findings` section with the numbers, the skip list, and a recommended backfill scope for T-031, settled
with the user.
