---
id: T-021
title: "Topic relevance scoring (LLM plumbing + first signal)"
milestone: M5
status: todo
blocked_by: []
---

## Goal
The first signal for ranking suggestions: a relevance score per topic for every article, from a cheap model,
with each article's priority set to its highest topic score. Backend and API only; T-022 shows it.
This ticket also builds the plumbing every later LLM feature reuses (T-023, T-024).

## Scope
- **Topics**: a handful, defined in a prompt file in git (name + a short description of what counts). Start with:
  agent building (coding and non-coding agents together for now), LLM evals, agentic SDLC.
- **LLM client** (`clients/`): one thin client over the provider SDK, faked in tests. Settles D-05 (direct SDK,
  no LangChain/LangGraph: there is no branching here) and D-07 for the cheap tier (try Jev or a similar
  cheap classifier/decision model, per Q-12).
- **Prompt versioning** as in architecture.md "Prompt versioning": prompts are files, `prompt_hash` = short sha
  of name + template, `prompt` table filled on first use. Each topic's description is part of its prompt, so
  editing one topic versions only that topic.
- **`rating` table** as sketched in architecture.md (long format, `dimension = relevance:<topic>`, `rater`,
  `model`, `prompt_hash`, history kept, no overwrite).
- **Priority**: max over the article's latest topic scores, stored on `document` so the list endpoint can sort
  on it (rating stays the source of truth; the scoring service rewrites priority after each run).
- **Scoring runs**: new articles are scored automatically by the T-019 poller after a refresh, in parallel on
  the thread pool. Failures are recorded and retried on the next pass, never block ingestion.
- **Backfill is opt-in**: a command (`make score ...`) scores chosen dimensions over chosen articles: unscored
  only, or only rows on an outdated `prompt_hash`. Nothing re-scores automatically when a prompt changes.
- **API**: `priority` (and per-topic scores on the detail) on documents; `sort=priority` on `GET /api/documents`.

## Out of scope
- Criteria scores and how they combine into priority (T-023). Summaries (T-024).
- Topic filter, personalized relevance (after M8 feedback), topic tags (Q-14). Evals (M9), LangSmith (D-06).
- Suggestions view, triage, landing page change (M6).

## Open points (settle in /plan-ticket)
- **Scale**: 1-5 (Q-05 lean) or the model's yes/no probability (0-1)? Recommend whatever the chosen model
  does best, stored with `scale`; priority normalizes to 0-1.
- **One call per topic or one call for all topics?** Recommend one per topic: matches "a judge per topic",
  versions and backfills per topic, and calls are cheap at this tier.
- **Input**: recommend title + first N tokens of `content_text` (cap set in the plan); stubs score on title +
  feed summary.
- **Scoring backfill scope**: the dev DB holds many imported feeds, some with history back to 2007. Q-13 is
  settled: automatic scoring only for articles published on or after 2022-11-01; older and undated articles
  (NULL `published_at`) are scored on demand only. Within that, recommend the first scoring run covers the last
  90 days, and the command takes a `--since` date (not before the cutoff without an explicit override) and
  prints the article count before it runs.
- **Which version counts when a prompt changed but wasn't backfilled?** Recommend the latest row per
  (article, dimension), whatever its version: an old score beats none.
- **Model check**: no evals, but hand-check ~20 real articles (some on-topic, some not) before settling D-07,
  and note what you see in the build log.
