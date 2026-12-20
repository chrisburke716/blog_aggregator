---
id: T-021
title: "Topic relevance scoring (LLM plumbing + first signal)"
milestone: M5
status: in-progress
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

The ticket's original open points (scale, calls per topic, input, backfill scope, which version counts,
model check) are answered or carried into `## Plan` below.

## Spike findings (2026-12-19)
Which cheap model to use for topic relevance? This comparison is from vendor docs, not a bake-off.

| | Jev (TypeSafe AI) | OpenAI Decisions API (`gpt-6-luna`) | Cheap general LLM (Haiku 5.5, GPT-5 nano, Gemini 2.5 Flash-Lite) |
|---|---|---|---|
| Output | `Noul` 0-1, `Score` (≤10 levels, float + per-level probs), `Choice` | `predicate` probability 0-1, `score` (2-10 levels), `choice` | Integer the model writes; no probabilities from Claude |
| Calibration | Claimed ("0.8 right ~80% of the time") | Not claimed; set thresholds from labels | None |
| Questions per call | Many, one shared input | 1-400, one shared input | One prompt (or one structured reply) |
| $/1M tokens in / out | $0.042 / $0 (output "currently free"; price via OpenRouter) | $0.10 / $0 | $0.05-0.10 / $0.40-0.50 |
| Catches | Small vendor, closed, values shift between releases; 32k input + question limit | None found beyond no rationale | Would also do T-024 summaries |

Cost from the dev DB (2026-12-19): 1,315 articles, 520 on or after the 2022-11-01 cutoff, ~56 new per month;
`content_text` averages ~11.4k chars, ~6.3k capped at 8k (~1.6k tokens, ~4 chars/token, not tokenized). At
~2k tokens per article with all topics as questions in one call: all 520 ≈ 1.1M tokens ≈ **$0.11** on Decisions,
ongoing ≈ $0.01/month, 100× today's volume ≈ $1/month. Cost does not decide between these options.

**Decision:** OpenAI Decisions API (`gpt-6-luna`, predicate questions). The user has a key, and wants something
working before comparing. Comparing against Jev / Haiku is deferred until feedback is easy to collect (M8/M9).

## Plan
User-visible: only through the API (`priority`, per-topic scores, `sort=priority`) and a `make score` command.
The UI is T-022. Resolves D-07 (cheap tier), Q-05 (relevance scale), and the shape of D-05's client.

1. **Settings + client** (`config.py`, `.env.example`, `clients/decisions.py`, `pyproject.toml`: `openai`).
   `BLOG_AGG_OPENAI_API_KEY` (SecretStr, optional) and `BLOG_AGG_DECISION_MODEL` (default `gpt-6-luna`).
   `DecisionClient.predicates(text, questions: dict[name, instructions]) -> dict[name, float]` wraps
   `client.decisions.create` (`openai` ≥ 3.74). Raises
   `DecisionError` on API errors or a missing answer. It's a decision client, not a generic `LLMClient`; T-024's
   chat client will be a separate one. Tests (with a stub transport, no network): maps each predicate answer back
   to its name; an API error raises `DecisionError`; a response missing a question raises `DecisionError`.
2. **Topics + prompt versioning** (`prompts/relevance.toml`, `services/prompts.py`). The TOML holds one shared
   instruction template plus `[[topic]]` entries (`key`, `name`, `description`), read with `tomllib`. Each topic
   renders to its own predicate instructions. `prompt_hash` = first 12 hex chars of sha256 of
   (`relevance:<key>` + rendered text). Tests: editing one topic's description changes only its hash; editing the
   shared template changes every hash; the hash is the same across runs; a topic file with a duplicate key fails
   to load.
3. **Schema** (`models/rating.py`, `models/prompt.py`, `document.priority`, one Alembic migration).
   - `prompt(hash pk, name, template, created_at)`.
   - `rating(id, document_id fk cascade, dimension, score float, scale, rationale null, rater, model,
     prompt_hash fk, created_at)`, indexed on `(document_id, dimension, created_at)`.
   - `document.priority` float null, indexed.

   Repos: `RatingRepo` (add, latest per dimension for a document, documents missing a current-hash rating) and
   `PromptRepo.ensure`. Tests: ratings keep history (a second score adds a row); latest-per-dimension returns
   the newest row whatever its hash; `ensure` is idempotent; "needs scoring" lists unscored documents and, with
   `outdated=True`, documents whose latest rating has a different hash, honoring a `since` date and the
   NULL-`published_at` exclusion.
4. **ScoringService** (`services/scoring.py`). `score(documents, topics)`: one Decisions call per article, with
   one predicate question per topic. It writes one `rating` row per topic (`rater=llm`, `scale=prob`, model,
   hash) and sets `priority` = max over the latest rating of each *current* topic, then commits per article. The
   input is the title plus the first 8,000 chars of `content_text`; stubs and empty content use title + excerpt.
   Runs in parallel with `map_in_sessions`. A failed article is logged and left unscored, so the next pass
   retries it (`# shortcut: no error record or backoff, add one if an article fails repeatedly`). Tests with a
   fake client:
   - scores land as rows and priority is their max;
   - one article's error doesn't stop the others, leaves it unscored, and leaves its priority unchanged;
   - re-scoring one topic leaves the other topics' rows alone and recomputes priority;
   - a topic removed from the file stops counting toward priority;
   - articles published before the cutoff, or undated, are skipped by `score_pending`;
   - the input is truncated at the cap, and a stub uses its excerpt.
5. **Automatic scoring** (`services/ingestion.py` `poll_feeds`, `main.py`): after each tick's refresh, call
   `score_pending(stop)`, which covers unscored articles in the cutoff window. With no API key, scoring is off
   and a warning is logged once. Tests: a tick scores newly ingested articles; with no client configured the tick
   still refreshes feeds and scores nothing.
6. **Backfill command** (`blog_aggregator/score.py`, `make score`):
   `make score ARGS="[--topic KEY ...] [--since YYYY-MM-DD] [--outdated] [--pre-cutoff] [--yes]"`.
   - The default scope is articles missing a rating for the chosen topics.
   - `--outdated` also takes rows whose rating has an old hash.
   - `--since` before the cutoff needs `--pre-cutoff`.
   - It prints the count and estimated tokens and asks before running, unless `--yes`.

   Tests: counts the right articles for each flag; refuses a pre-cutoff `--since` without `--pre-cutoff`; scores
   nothing when the answer is no.
7. **API** (`schemas/document.py`, `routers/documents.py`, `DocumentService`, `make gen-api`):
   - `DocumentSummary.priority: float | None`.
   - `DocumentDetail.scores: [{topic, name, score, model, scored_at}]`, the latest per current topic.
   - `GET /api/documents?sort=newest|priority` (default `newest`). Priority sorts descending with nulls last,
     then newest first.

   Tests: sort by priority puts unscored articles last; the default order is unchanged; detail shows the latest
   score per topic; an invalid `sort` returns 422.
8. **Model check** (needs your key in `backend/.env`): score real articles, hand-check about 20 (some on-topic,
   some not) and note what you see in the build log before closing D-07.

Docs: `architecture.md` (rating/prompt now built, decision client, topics file), `.env.example`, README
(`make score`, key setup), `TRACKER.md` (D-07, Q-05, D-05 notes).

### Open points
1. **One call per article, all topics as questions** (the ticket recommended one call per topic). The Decisions
   API shares one input across questions, so this is about 2.5× cheaper with no loss: each topic keeps its own
   hash and row, and a one-topic backfill asks only that question.
   **Recommend:** one call per article.
2. **First automatic run scope.** The ticket recommended the last 90 days first. The whole cutoff window (520
   articles) costs about $0.11 once.
   **Recommend:** score everything unscored since 2022-11-01 automatically, and drop the 90-day first run.
3. **Topic wording.** Draft instructions: "The article is substantially about {name}: {description}". Draft
   descriptions:
   - *Agent building*: designing, building or running LLM agents, coding or not: architectures, tool use,
     orchestration, memory, harnesses.
   - *LLM evals*: evaluating LLMs and LLM apps: eval design, benchmarks, LLM-as-judge, test sets, catching
     regressions.
   - *Agentic SDLC*: AI agents in the software lifecycle: agents writing, reviewing or testing code, and how teams
     change their process around them.

   **Recommend:** start with these, and tune after the model check (each edit only re-versions that topic).
4. **API key name.** `BLOG_AGG_OPENAI_API_KEY` follows the settings prefix rule. The SDK's own `OPENAI_API_KEY`
   would be an exception.
   **Recommend:** `BLOG_AGG_OPENAI_API_KEY` in `backend/.env`.

*Settled 2026-12-20: all four as recommended (one call per article; whole cutoff window scored automatically;
draft topic wording; `BLOG_AGG_OPENAI_API_KEY`, now in `backend/.env`).*

No architecture exceptions needed. Layers: poller/command → `ScoringService` → `RatingRepo`/`PromptRepo` +
`DecisionClient`. Sync, threads via `map_in_sessions`, service commits.

*Go-ahead 2026-12-20*

## Build log
