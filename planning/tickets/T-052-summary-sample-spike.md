---
id: T-052
title: "Spike: compare summary models and prompts on a sample"
milestone: M4
status: todo
blocked_by: []
---

## Goal
Choose the model, prompt and backfill scope for summaries (T-024) from real output I've read, and measure the real
cost. Settles Q-17 and the mid tier in D-07.

## Scope
- A throwaway script in `planning/spikes/` over a copy of the real DB. No app code.
- Sample of about 20 articles: some high scorers for each topic, plus some low scorers.
- Models: `gpt-6-luna` and `gpt-6.1-terra`; check the IDs and prices first (T-030's are from 2026-12-23).
- Prompts: (a) generic, "why might this interest me?"; (b) the same with the topic criteria, without the scores.
  Both ask for one or two sentences and may say that an article doesn't fit the topics.
- A local HTML page showing each article's summaries side by side, with the model hidden, for me to judge by hand. No
  LLM judge.
- Record actual input, output and reasoning tokens per article, and the backfill cost they imply.

## Done when
- [ ] The user has reviewed the sample and picked a model and prompt.
- [ ] `## Findings` has measured cost per article, and the backfill scope that stays under $10.
- [ ] T-024's open points, Q-17 and D-07 are updated.
