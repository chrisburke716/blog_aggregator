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
Every step was written test-first. Each red run failed for the right reason: `NotImplementedError` from stubs,
the new `poll_feeds` argument, missing `priority`, and `sort` being accepted. Collection errors came first and
were fixed with stubs.

**Step 1**: `openai` 3.74.1 has `client.decisions.create`, so no HTTP fallback was needed. A refused
question is dropped from the result instead of raising, so the other topics still count. Added
`decision_client(settings)`, which returns None when there's no key; it's shared by `main.py` and `make
score`. `conftest` forces `openai_api_key=None`, so tests never read the real key from `backend/.env`.

**Step 2**: topics moved to `services/topics.py` instead of the planned `services/prompts.py`.

**Step 3**: "latest" means highest `rating.id`, not `created_at`, so two rows in the same second still
order. `needing()` also excludes articles of removed feeds.

**Step 4**: a refused topic gets no row, so that article is asked again each tick (a `shortcut:` comment marks it).

**Step 5**: as planned. Scoring runs in its own try block after the refresh and backfill, so a scoring failure can't skip a feed refresh. `main.py` closes the decision client on shutdown, like the feed client.

**Step 6**: `--pre-cutoff` without `--since` means every dated article. `--help` works without a key.

**Step 7**: `DocumentRepo.list_newest` was renamed `list_page(sort=...)`. `DocumentDetail.scores` has a
`[]` default, filled by the router (re-validating from a dict lost the `feed_title` alias path). It is still
required in the generated TS types. Frontend test fixtures gained `priority` and `scores`.

**Step 8** (model check, 2026-12-20): scored the 86 articles since 2026-10-01 on a copy of the dev DB in
~4 s (8 threads), for under $0.02. The estimate for all 520 is ~884k tokens, ~$0.09.
- Distribution: 16 articles at ≥0.5, 50 at <0.1, mean 0.21. Spread is wide, with most articles near 0.
- Top of the list, all correct: Eugene Yan's two evals posts (1.00 evals), "Lies, Damned Lies, and AI
    Benchmarks" (0.97 evals), "What is Codemode" (0.96 agents), Joy & Curiosity #105 (0.94 SDLC), Simon
    Willison's agent-sandbox posts (0.90-0.93 agents).
- Bottom of the list, all correct: unrelated posts (pelicans, TTS, MongoDB, lock poisoning) scored 0.00.
- Middle band (0.1-0.6), plausible: talk recaps, Datasette agent plugins, general AI-industry posts.
    "Meaningful Human-in-the-Loop Checking of GenAI Synthesis" scored only 0.13 on evals, which is arguably
    low. "Substantially about" reads strict, which suits ranking. Tune the wording once there's feedback.

## Review
`/multi-review` (2026-12-20): bugs, ponytail, spec and frontend reviewers.

**Fixed:**
- **Articles were re-asked about topics they already had** (all three backend reviewers). `pending()` picks an
  article missing *any* topic, and `_score_one` then asked about *all* of them. So a new topic re-asked every
  article in the window about every topic, and a refused topic added rows for the other topics every tick.
  Now each article is asked only the topics it is missing (or, with `--outdated`, the ones with an older
  prompt). The cost estimate in `make score` counts only those. Tests: one missing topic → only that question;
  a refused topic is asked again alone with no duplicate rows; `--outdated` asks only the stale topic; the
  estimate counts only missing topics.
- **Priority stayed stale after a topic was removed** (spec). `score_pending` now starts with
  `refresh_priorities()`, which recomputes `priority` from stored ratings with no API call. Test added.
- **Missing guard comment on `rating`** (spec): it is deliberately not unique per (document, dimension).
- **Undated articles could never be scored** (spec q). Q-13 and `architecture.md` say undated articles are
  scored on demand. `make score --pre-cutoff` without `--since` now includes them. Test added.
- **`make score` alongside `make dev` double-scores** (bugs, ponytail). The help text says to stop `make dev` first.
- **`make score` always exited 0** (bugs). It now exits 1 when an article failed.

**Dropped:**
- **Cache `load_topics()` per request** (bugs, ponytail nit). A small TOML read per request is cheap for one
  user, and reading it fresh lets topic edits show up without a restart.
- **Should the poller auto-score a newly added topic over the whole window?** (bugs q). Yes, this is the
  settled open point 2. With the fix it asks only the new topic, about $0.03 for 520 articles.
- Frontend: no findings.

### Lessons
- I built steps 1–7 without `/orchestrate`, so the build log missed the `**Step N**` form and a step 5 entry.
  Start with `/orchestrate` once the plan has its go-ahead.
- The over-asking bug was in the plan: "one call per article" was settled without asking "which topics per
  call?". When a plan batches work, say what goes in each batch, and write a test for the partial case.

## Manual QA
### Walkthrough
1. [x] `make migrate`, then `make score`, and answer `n`. → It prints "520 articles to score on agent_building,
   llm_evals, agentic_sdlc: ~880k input tokens, ~$0.09" and scores nothing.
2. [ ] `make dev`, and watch the log for a minute. → No warning about the key. After the first tick:
   `scored N of N pending articles`.
3. [x] `curl -s 'localhost:8000/api/documents?sort=priority&limit=10' | jq '.items[] | [.priority, .title]'`. →
   Articles about evals or agents first, with priorities near 1.
4. [x] `curl -s localhost:8000/api/documents/<id of the top one> | jq .scores`. → Three entries (agent building,
   LLM evals, agentic SDLC), each with a 0-1 score, model `gpt-6-luna` and a `scored_at`.
5. [x] The app at :5173 looks exactly as before: the list is still newest first, and nothing about scores shows (T-022).

### /qa checks
/qa run 2026-12-20 at 3a36502:
1. [x] With no OpenAI key, the API starts and logs "BLOG_AGG_OPENAI_API_KEY is not set: topic scoring is off".
   `GET /api/documents` returns 200 with `priority: null` on every item. (QA: api.log has the warning; `GET /api/documents` 200, 11 items, every `priority` null)
2. [x] `make score` against the QA DB, answering `n`: it prints a count and a ~$ estimate, and the DB has no
   `rating` rows afterwards. (QA: "10 articles to score … ~6,072 input tokens, ~$0.00"; answered n → 0 rating rows)
3. [x] `make score ARGS=--yes` (real API, fixture articles since the cutoff): every article in the window gets
   one rating per topic, and an immediate re-run reports "0 articles". (QA: "scored 10 of 10"; 30 rows = 10 docs × 3 dimensions; re-run "0 articles to score")
4. [x] `make score ARGS="--since 2019-01-01"` exits with an error naming `--pre-cutoff`, and makes no API call. (QA: "error: --since before 2022-11-01 needs --pre-cutoff", no request logged)
5. [x] `GET /api/documents?sort=priority`: priorities are non-increasing, then the unscored (pre-cutoff)
   articles with `null`. `GET /api/documents` (default) is still newest first. (QA: priority order 0.86, 0.62, 0.61, 0.58, 0.5, 0.29, 0.25, 0.15, 0.14, 0.13, null (the 2020 article); default order newest first, 2026-12-09 … 2020-01-01)
6. [x] `GET /api/documents?sort=bogus` returns 422. (QA: 422)
7. [x] `GET /api/documents/<scored id>`: `scores` has three entries with topic, name, score in [0, 1], model
   and a UTC `scored_at`. An unscored article has `scores: []`. (QA: "Inspect AI…" 0.86: agent building 0.80, LLM evals 0.86, agentic SDLC 0.16, gpt-6-luna, `scored_at` ends in Z; the unscored article has `scores: []` and priority null)
8. [x] UI: the article list and an article page render with the new API fields, with no console errors or
   warnings. (QA: list and article page rendered, console clean; screens/8-list.png, 8-article.png)
9. [ ] With `make dev` and real feeds, a newly ingested article gets a priority within one poll tick. Tests
   cover this offline; the QA stack doesn't poll. (needs you: needs real feeds and polling, which the QA stack turns off; walkthrough step 2 covers it)
   Skipped by the user 2026-12-20: waiting for a new post takes too long. Covered by
   `test_a_tick_scores_unscored_articles_when_a_decision_client_is_configured`; watch for it after merge.

Explainer: ~/explainers/2026-12-20-T-021-topic-relevance-scoring.html at 1db4b2f
