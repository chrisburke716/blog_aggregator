# Blog Aggregator — Tracker

Top-level tracker. Source of requirements: [`blog_aggregator_initial_notes.md`](../blog_aggregator_initial_notes.md).
Individual work items live in [`tickets/`](tickets/), one file per ticket.

**Conventions**
- Ticket IDs: `T-NNN`. Open questions: `Q-NN` (product) and `D-NN` (technical decision).
- Status: `todo` · `in-progress` · `blocked` · `review` · `done` · `dropped`.
- A ticket's `blocked_by` lists the `Q-`/`D-`/`T-` items that must be resolved first.
- When a question is resolved, record the answer + date in the Decision Log at the bottom and update any tickets it unblocks.

---

## Milestones

| #  | Milestone | Status | Notes |
|----|-----------|--------|-------|
| M0 | Planning: tech stack, architecture, tracking | done | Stack (T-002), architecture (T-004), testing approach ([docs/testing.md](../docs/testing.md)) |
| M1 | Project setup: scaffolding, tooling, Claude context | done | Backend (T-005) and frontend (T-006) scaffolds, Claude context (T-007), CI (T-014) and the `/qa` skill (T-015) |
| M2 | POC: pull articles from 1 RSS feed and display | done | DB (T-008), ingestion (T-009), read API (T-010), article list + page with Refresh (T-011). Q-01/Q-07 to revisit now that the POC runs |
| M3 | Add feeds manually | done | Feeds API (T-012): add by feed or homepage URL, list, soft remove. Feeds view UI (T-013): sidebar, per-feed pages, add and remove. Second feed (T-017): hamel full posts and stub extraction, Blogger backfill endpoint. OPML import (T-018): sidebar button, per-feed results. Polling (T-019): background poller every 5 min, parallel refresh and import, automatic Blogger backfill. Placeholder dates (T-025): feed dates before 1900 (Hugo's year-1) parse as undated, stored ones cleared by migration. Article rendering (T-020): KaTeX math and Blogger spacing tidied on the article page |
| M4 | Summaries ("why I'd care") | todo | Comes after M5's first signal: summaries help decide whether to read, not prioritize. T-024. Automatic runs only for articles published on or after 2022-11-01; older and undated ones on demand (Q-13) |
| M5 | Scoring / rating | in-progress | First LLM work (goes before M4). Topic relevance from a cheap model, priority = max over topics (T-021), shown and sortable (T-022, done: top-topic chip in the list, all topic scores on the article, Newest \| Top in the URL), criteria scores demote (T-023). Scores versioned by `prompt_hash`; backfill opt-in per dimension. Same 2022-11-01 cutoff for automatic scoring (Q-13) |
| M6 | Suggestions (from feeds) | done | Views and article states from [views-and-states.md](views-and-states.md). Article state on `document` (T-027, done: `triage`/`triaged_at`/`done_at`/`opened_at`, `POST /api/documents/{id}/{action}`, `triage`/`done`/`scored` filters and `triaged`/`done` sorts), Suggestions view + row actions and landing on Suggestions (T-028, done: `/` is Suggestions, All feeds at `/feeds`, toggle row actions, undo snackbar), Library view (T-029, done: `/library` with Queue and Done tabs, undo on both). Save only: every M6 suggestion comes from a followed feed, so "follow feed" waits for M7 (Q-02) |
| M7 | Suggestions from in-article links | in-progress | First-order links only: from articles of followed feeds, never from linked articles. A link counts only if its page advertises a feed and reads as an article (150+ words, skip list); everything else is ignored, so no feedless documents. Linked articles get a `candidate` feed and `source=link`, are scored whatever their date, and show in Suggestions and Library, not All feeds. Volume and cost spike done (T-030: backfill all post-cutoff, then per poll), then link resolution (T-031), API (T-032), FE linked articles + suggested feeds + follow (T-033), feed citation graph (T-034, lower priority). Declining suggested feeds deferred (Q-11) |
| M8 | Accepting feedback (my ratings) | todo | Blocked on Q-06. Includes a one-click "great" rating (replaces favorites, Q-03). Feedback later feeds a personalized relevance score (a profile built over time), on top of the topic scores |
| M9 | Using feedback: prompt tuning + evals | todo | Wait for real feedback data, not synthetic. Includes comparing the relevance model (OpenAI Decisions, T-021) against Jev and Haiku on that data |
| M10 | Suggestions from web search | todo | Blocked on Q-10 |

## Tickets

| ID | Title | Milestone | Status | Blocked by |
|----|-------|-----------|--------|------------|
| [T-001](tickets/T-001-ticket-tool.md) | Choose ticket / tracking tool | M0 | done | — |
| [T-002](tickets/T-002-tech-stack.md) | Finalize tech stack | M0 | done | — |
| [T-003](tickets/T-003-feed-content-spike.md) | Spike: sample feed content (size, full vs truncated) | M0 | done | — |
| [T-004](tickets/T-004-architecture.md) | Architecture doc + data model v0 | M0 | done | — |
| [T-005](tickets/T-005-backend-scaffold.md) | Backend scaffold (FastAPI, tooling, tests) | M1 | done | — |
| [T-006](tickets/T-006-frontend-scaffold.md) | Frontend scaffold (React, MUI, TanStack Query) | M1 | done | — |
| [T-007](tickets/T-007-claude-context.md) | Claude context: CLAUDE.md + frontend skills | M1 | done | — |
| [T-014](tickets/T-014-ci.md) | CI: run make check on every PR | M1 | done | — |
| [T-015](tickets/T-015-qa-skill.md) | QA skill: Claude runs the manual QA checks | M1 | done | — |
| [T-016](tickets/T-016-orchestrate-skill.md) | Orchestrate skill: run a ticket through the workflow | — | done | — |
| [T-008](tickets/T-008-db-setup.md) | DB setup: feed + document | M2 | done | — |
| [T-009](tickets/T-009-rss-ingestion.md) | RSS → DB ingestion (single feed) | M2 | done | — |
| [T-010](tickets/T-010-document-read-api.md) | Document read: repo + service + API | M2 | done | — |
| [T-011](tickets/T-011-fe-feed-view.md) | FE: article list + article page | M2 | done | — |
| [T-012](tickets/T-012-feed-api.md) | Feed service + API (add/list/remove feeds) | M3 | done | — |
| [T-013](tickets/T-013-fe-add-feed.md) | FE: manage feeds + filter by feed | M3 | done | — |
| [T-017](tickets/T-017-second-feed-quirks.md) | Second feed: hamel stubs extraction + Blogger backfill | M3 | done | — |
| [T-018](tickets/T-018-opml-import.md) | OPML import | M3 | done | — |
| [T-019](tickets/T-019-scheduled-polling.md) | Scheduled polling + parallel refresh | M3 | done | — |
| [T-020](tickets/T-020-article-rendering.md) | Article rendering: math and `<br>` runs | M3 | done | — |
| [T-021](tickets/T-021-topic-relevance-scoring.md) | Topic relevance scoring (LLM plumbing + first signal) | M5 | done | — |
| [T-022](tickets/T-022-fe-scores-sort.md) | FE: show relevance scores, sort by priority | M5 | done | T-021 |
| [T-023](tickets/T-023-criteria-scores.md) | Criteria scores (self-promotion, sensationalism) in priority | M5 | todo | T-021 |
| [T-024](tickets/T-024-summaries.md) | Summaries: decide whether to read | M4 | todo | T-021 |
| [T-025](tickets/T-025-placeholder-dates.md) | Treat year-1 placeholder dates as undated | M3 | done | — |
| [T-026](tickets/T-026-qa-stack-per-worktree.md) | Parallel worktrees: own ports, data and env per worktree | — | done | — |
| [T-027](tickets/T-027-article-state-api.md) | Article state: triage, done, opened (backend) | M6 | done | — |
| [T-028](tickets/T-028-fe-suggestions-view.md) | FE: Suggestions view and article actions | M6 | done | — |
| [T-029](tickets/T-029-fe-library-view.md) | FE: Library view (Queue, Done) | M6 | done | — |
| [T-030](tickets/T-030-link-volume-spike.md) | Spike: link volume and LLM cost of linked articles | M7 | done | — |
| [T-031](tickets/T-031-link-resolution.md) | Link resolution: linked articles and candidate feeds | M7 | in-progress | — |
| [T-032](tickets/T-032-link-api.md) | API: links on articles, candidate feeds, suggestions from links | M7 | todo | T-031 |
| [T-033](tickets/T-033-fe-linked-articles.md) | FE: linked articles, suggested feeds, follow | M7 | todo | T-032 |
| [T-034](tickets/T-034-feed-graph.md) | Feed citation graph | M7 | todo | T-032 |
| [T-035](tickets/T-035-flaky-article-retry-test.md) | Flaky test: article load error Retry | — | done | — |
| [T-036](tickets/T-036-load-timeouts-feed-button-tests.md) | Test timeouts under CPU load: feed add/remove tests | — | todo | — |

M5 and M4 tickets written 2026-12-19 (T-021..T-024); M6 tickets 2026-12-21 (T-027..T-029); M7 tickets 2026-12-23 (T-030..T-034, plus T-035 flaky test); M8+ still to write.

---

## Open questions — product

| ID | Question | Blocks | Current lean |
|----|----------|--------|--------------|
| Q-01 | ~~Core framing: library vs feed aggregator vs hybrid. What are the top-level views?~~ **Resolved:** hybrid, three named views over one article list | M6, FE beyond POC | Suggestions (untriaged from all sources, followed feeds included, by score) · Feeds (all or per feed, newest first) · Library (saved queue, done). See [views-and-states.md](views-and-states.md) |
| Q-02 | Accepting a suggestion: add article to library, or add its feed? | M7 | Separate actions: "save article" and "follow feed". M6 needs only save: its suggestions all come from followed feeds, so "follow feed" lands with candidate feeds in M7: the per-feed page of a candidate feed gets a Follow button (T-033), using the existing `POST /api/feeds` |
| Q-03 | ~~Save vs favorite: one concept or two?~~ **Resolved:** no favorite flag. Saved is a queue (saved and not done); "this was great" is a user rating (M8) | Library feature | Rating details at M8. See [views-and-states.md](views-and-states.md) |
| Q-04 | Relevance — relevant to *what*? Per-topic scores, one topic collection, or a personal profile (evolving)? | M5 | Per-topic scores for a handful of fixed topics (agent building, LLM evals, agentic SDLC); priority = max over topics. Personalized profile later, from M8 feedback. See T-021 |
| Q-05 | ~~Which score dimensions, on what scale?~~ **Resolved for relevance (T-021):** one 0-1 probability per topic (Decisions API predicate), `scale=prob`; priority = max | M5 | Criteria scores (self-promotion, sensationalism) still to settle in T-023, same `rating` table. Evals on the ratings stay binary. |
| Q-06 | Do I need "mark irrelevant"? Separate projects/topics? | M8 | Undecided — may fold into Q-04 |
| Q-07 | ~~Page structure: landing page? Separate feed vs suggestions pages? Per-feed detail page?~~ **Resolved:** named views (Q-01), filters in the URL, search as a header box over all articles, per-feed pages | FE beyond POC | Landing on All feeds until scoring (M5), then Suggestions |
| Q-08 | ~~When does ingestion happen? On refresh, on schedule? What if the app/laptop is off?~~ **Resolved for the POC (T-009):** as leaned | T-009 (partial), M3 | POC: manual "refresh" endpoint + refresh-on-startup. Scheduling done in T-019 (poller, hourly by default). |
| Q-09 | Mobile access: export/sync library to an existing tool (Readwise, Instapaper, OPML/RSS-out)? | Post-M8 | Defer |
| Q-10 | Web search: what sources? Cost controls given lower precision? | M10 | Defer |
| Q-11 | LLM feed features: feed profiles (topics, quality) and suggested feeds (a `candidate` feed I keep saving articles from) | Post-M5, M7 | Keep room, build later. Suggested feed = a query over candidate feeds. Suggested feeds built in M7 (T-032/T-033): candidate feeds sorted by saved articles, no threshold. Declining one deferred until the list gets noisy; when built it is not a blocklist and must be revisitable |
| Q-12 | ~~"jev filter?"~~ **Resolved:** use a cheap classifier tier (Jev or a similar model from another provider) as a pre-filter before full LLM scoring | M5 cost planning | Two tiers: cheap classifier triages everything (especially web/link suggestions), full LLM only for survivors. Benchmark against the full LLM on my feedback data (M9). |
| Q-13 | ~~How far back should backfill go?~~ **Resolved:** no ingestion cutoff; automatic LLM processing (summaries, scoring) only for articles published on or after 2022-11-01 (ChatGPT's release). Older and undated articles stay stored and readable, processed on demand | M4, M5 | Storage is small and backfill is a one-off, so LLM cost is the only cost that matters. Hugo's year-1 placeholder date becomes "undated" in T-025 |
| Q-14 | Topic tags: my own fixed labels, or LLM-suggested tags I accept? | Post-M5 | Defer. Fixed labels overlap topic relevance; automated tags only as suggestions I accept, and only if cheap enough to backfill |

## Open questions — technical

| ID | Decision | Blocks | Current lean |
|----|----------|--------|--------------|
| D-01 | ~~Database: SQLite vs MongoDB vs other~~ **Resolved (T-008):** implemented as leaned | T-004, T-008 | **SQLite + JSON columns** (see T-002 for tradeoffs) — single file, no server, flexible fields via JSON, FTS5 for search. Mongo would need a running server/container. |
| D-02 | Run model: local processes vs docker-compose | T-005, Q-08 | Local processes (`uv` + Vite) to start; containerize only if needed |
| D-03 | Python tooling: `uv`, `ruff`, `pytest`, `pyright`/`mypy` | T-005 | uv + ruff + pytest + pyright |
| D-04 | ~~Libraries: RSS parsing, full-text extraction, article rendering, FE routing~~ **Resolved (T-017):** all in use; trafilatura for stubs with a real URL | T-005, T-006, T-011 | feedparser; trafilatura (if feeds are truncated — T-003); sanitized HTML rendering (DOMPurify); TanStack Router |
| D-05 | ~~LangGraph vs plain LangChain / direct SDK for LLM features~~ **Resolved:** direct provider SDK behind our own client | M5 | Services call an `LLMClient` in `clients/`, never the SDK, so a second provider or a later switch to LangChain is one adapter. LangGraph only where a feature has real branching (M7 link classification is a candidate). T-021: decisions get their own `DecisionClient` (not a chat API); T-024's chat client is a separate one |
| D-06 | LangSmith for tracing/evals | M9 | Defer: no evals until real failure modes and feedback exist |
| D-07 | LLM provider + model tiers, cost budget per article | M5, M4 | **Cheap tier settled (T-021):** OpenAI Decisions API `gpt-6-luna`, ~$0.0002 per article. Mid tier for summaries still open (T-024) |
| D-08 | ~~Stored content format: raw HTML, cleaned HTML, markdown, or several~~ **Resolved (T-008):** implemented as leaned | T-008 | Per T-003: raw HTML + sanitized display HTML + plain text (LLM/search). Max seen ~29k tokens. |
| D-10 | Ingestion design for per-source quirks: pagination backfill (Blogger), sitemap backfill, link-out stubs with non-unique guid. **Partly done (T-009):** generic adapter and the dedupe fallback chain; Blogger backfill (detected from `<generator>`) and stub extraction in T-017; sitemap backfill later | T-009, T-017 | Pluggable per-feed-type adapters; dedupe key falls back to hash(feed, title, date). See T-003 findings. |
| D-09 | Ticket / tracking tool | everything | See T-001 |

---

## Decision log

| Date | ID | Decision | Notes |
|------|----|----------|-------|
| 2026-12-23 | T-030 | Link backfill scope: all followed-feed articles from 2022-11-01 that feeds still carry (~1,800 fetches, ~380 linked articles), then new articles at each poll (~34/month). Skip list and path rules from T-030's Findings; discovery checks the page, then the site root | Cost doesn't separate the options: under $3 once with Terra summaries for every linked article, ~$0.20/month. Hit rate 21% after the skip list, ~75% of hits real posts. Script: `planning/spikes/t030_links.py` |
| 2026-12-23 | T-035 | Frontend tests that assert a loading or pending state hold the MSW response with `hold()` (`src/test/hold.ts`) and release it after the assertion; never `delay()` for this | `delay()` raced the assertion under load. docs/testing.md Frontend; frontend skill Testing. Load-only timeouts in the feed button tests carried to [T-036](tickets/T-036-load-timeouts-feed-button-tests.md) |
| 2026-12-23 | M7 | First-order links only: links are extracted from articles of followed feeds, never from linked articles. A link becomes a document only if its page advertises a feed (`<link rel="alternate">`), extracts as 150+ words and isn't on a domain skip list; it gets a `candidate` feed and `source=link`. Non-feed links are ignored, so M7 needs no feedless documents. No LLM link classification: relevance scoring sinks junk | [T-031](tickets/T-031-link-resolution.md); architecture.md "Candidate feeds" |
| 2026-12-23 | M7 | Linked articles are scored whatever their publish date (exception to Q-13's cutoff for `source=link`). Candidate feeds' articles show in Suggestions, Library and the candidate feed's page, not in All feeds (changes T-010's removed-only rule). Following a candidate makes feed ingestion match existing documents by URL too. Declining suggested feeds deferred (Q-11) | [T-031](tickets/T-031-link-resolution.md), [T-032](tickets/T-032-link-api.md) |
| 2026-12-23 | M7 | Backfill scope for link extraction waits on a volume and cost spike (T-030: linked articles, scoring cost, summary cost on `gpt-6-luna`/`gpt-6-terra`). Feed citation graph uses `react-force-graph-2d` (T-034) | [T-030](tickets/T-030-link-volume-spike.md) |
| 2026-12-21 | T-027 | Article state (`triage`, `triaged_at`, `done_at`, `opened_at`) is stored as columns on `document`, not a `document_state` table: one state per article, single user, and the column default covers every insert path (no missing state rows) | architecture.md data model; replaces the `document_state` sketch |
| 2026-12-21 | T-027 | "Opened" is recorded by an explicit `POST /api/documents/{id}/opened` from the article page; `GET /api/documents/{id}` stays read-only (no false opens from preloading or scripts, no write lock on reads) | [T-027](tickets/T-027-article-state-api.md) |
| 2026-12-21 | T-027 | Article actions are `POST /api/documents/{id}/{action}`, one route with an enum `action` (`save`, `dismiss`, `unsave`, `undismiss`, `done`, `undone`, `opened`), returning the updated `DocumentSummary`; a disallowed triage move, a repeat included, is a 409; done/undone/opened are idempotent | [architecture.md](../docs/architecture.md) API conventions; [T-027](tickets/T-027-article-state-api.md) |
| 2026-12-19 | T-020 | Article page renders LaTeX math with KaTeX in the frontend (after DOMPurify, `trust: false`), all feeds: `$$..$$`, `\[..\]`, `\(..\)`, and `$..$` only when the closing `$` isn't followed by a digit and the span isn't plain words with no TeX command (keeps money as text; pandoc's no-space rule rejected, it would drop lilian's `$ x $` math); TeX that fails to parse stays as text. Empty `<p><br></p>` spacers are removed and `<br>` runs cut to two, also at display | Display-only, no re-ingest. KaTeX's stylesheet is the one allowed library CSS file (frontend skill) |
| 2026-12-19 | T-025 | Undated documents (`published_at` NULL, including Hugo's year-1 placeholder) keep T-010's `created_at` fallback in list ordering; they don't sort last | One undated page today (Lil'Log's FAQ); it sinks as new posts arrive. Revisit if undated pages become common |
| 2026-12-19 | T-025 | Feed dates before 1900 are parsed as undated (NULL), not only year 1: feedparser shifts Hugo's `0001-01-01` placeholder to year 100 at `+0100` (1400 at `+1400`) | architecture.md data model (`published_at`); found in review |
| 2026-12-19 | Q-13 | No ingestion cutoff: backfill keeps taking whole histories. Instead, LLM work (M4 summaries, M5 scoring) runs automatically only for articles with `published_at` on or after a fixed 2022-11-01 (ChatGPT's release, not a rolling window); older and undated articles are processed on demand. A year-1 date (Hugo's placeholder for undated pages) is parsed as undated (T-025) | Data on 2026-12-19: 795 of 1,313 articles predate the cutoff (murat 589); the only undated entry is Lil'Log's FAQ page. architecture.md "Sketched, not built" |
| 2026-12-19 | D-05 | LLM features use the provider SDK directly, behind a thin `LLMClient` in `clients/`; no LangChain. Low risk: the client/service boundary keeps a switch to one adapter. Structured output via the SDK's JSON schema support; LangSmith (D-06) can still trace plain SDK calls | [architecture.md](../docs/architecture.md) |
| 2026-12-18 | T-019 | Polling is a stdlib daemon thread (no APScheduler): every 5 min it refreshes active feeds older than `BLOG_AGG_POLL_INTERVAL_MINUTES` (env only, default 60), then continues unfinished Blogger backfills. Refresh all and OPML import run feeds in parallel on a thread pool but stay synchronous. Refreshes write only at commit, under a per-feed lock instead of one process-wide lock | [T-019](tickets/T-019-scheduled-polling.md) |
| 2026-12-18 | T-018 | OPML import: `POST /api/feeds/import` takes the file text as JSON (no multipart), parsed with stdlib ElementTree; each `xmlUrl` goes through the add flow inside the request (slow until T-019), removed feeds are re-followed like a manual add, per-feed `added`/`already_following`/`failed` results; UI is an "Import OPML" button in the sidebar | [T-018](tickets/T-018-opml-import.md) |
| 2026-12-18 | T-017 | A stub whose feed URL is only the site URL (hamel's talks and notes) gets its real URL from a link on the site page whose text is exactly the entry's title, then is extracted like any stub. No match: stays a stub | [T-017](tickets/T-017-second-feed-quirks.md) |
| 2026-12-18 | T-017 | A feed item with no `content:encoded` whose description has 150+ words of text is stored as `full` (hamel.dev now puts whole posts in `<description>`); shorter descriptions stay stubs | [T-017](tickets/T-017-second-feed-quirks.md), architecture.md "Ingestion flow" |
| 2026-12-18 | T-017 | Stubs with a real article URL are extracted with trafilatura during refresh (`extracted`/`failed`, no retry); site-URL stubs stay `stub`. Resolves D-04 | [T-017](tickets/T-017-second-feed-quirks.md) |
| 2026-12-18 | T-017 | The adapter is detected at refresh from the feed's `<generator>` (Blogger), not from the URL pattern at add time. Backfill runs only via `POST /api/feeds/{id}/backfill`; automatic runs carried to T-019 | [T-017](tickets/T-017-second-feed-quirks.md), architecture.md |
| 2026-12-18 | T-013 | Feeds view UI: one feed's articles live on a page per feed (`/feeds/$feedId`, same list component and endpoint, `?page=` stays a query param). "Add feed" sits in the Feeds sidebar, "Remove" on the feed's page behind a confirm dialog (no undo); no separate manage-feeds page. Nav "Home" → "Feeds", heading "All feeds". Article list pages widen to `lg` with a sidebar; the article page stays `md` | [T-013](tickets/T-013-fe-add-feed.md) |
| 2026-12-18 | Q-03 | No favorite flag: "great" is a user rating (M8). Article triage `new` → `saved` \| `dismissed`, with unsave → new, dismiss allowed from saved, undo dismiss → new. Done is an independent flag (Library → Done includes unsaved articles). Untriaged articles never expire from Suggestions. Storage: `triage` enum + `triaged_at`, `done_at`, `opened_at`. Feeds view shows everything; an untriaged toggle is optional | [views-and-states.md](views-and-states.md) |
| 2026-12-18 | Q-01, Q-07 | Hybrid views: Suggestions, Feeds, Library as presets over one list endpoint; filters in the URL; search is a filter. Followed-feed articles appear in Suggestions. "Read" splits into triaged (saved/dismissed), done (finished, what matters) and opened (signal only); the UI avoids "read". Triage is a small state machine, the others are independent flags. Landing: All feeds until M5, then Suggestions | [views-and-states.md](views-and-states.md) |
| 2026-12-17 | T-012 | Adding a feed URL that already exists is idempotent: 200 with the feed (201 for new); `removed`/`paused`/`candidate` flip to `active` and refresh. `GET /api/feeds` lists followed feeds (not removed, not candidates), unpaginated (exception in architecture.md). Discovery uses `<link rel="alternate">` only. OPML import split to T-018; scheduled polling and parallel refresh to T-019 | [T-012](tickets/T-012-feed-api.md) |
| 2026-12-17 | T-011 | `POST /api/feeds/refresh` refreshes all `active` feeds (paused and removed skipped), always 200 with per-feed results. Article list pages by `?page=` (25 per page); Refresh returns to page 1, which settles the T-010 shifting-pages carry-over without a cursor. Articles open an in-app page linking to the original. Home page health placeholder removed. `react/no-danger` misses MUI components, so article HTML sits on a plain `<div>` | [T-011](tickets/T-011-fe-feed-view.md) |
| 2026-12-17 | Workflow | After `/qa` and before the user's manual QA, the agent makes an HTML explainer of the PR with the `explain-diff-html` skill (from Geoffrey Litt's gist), saved outside the repo in `~/explainers/`; `/orchestrate` checks for an `Explainer:` line in the ticket | CLAUDE.md step 6, `.claude/skills/orchestrate/` |
| 2026-12-17 | T-010 | `GET /api/documents` returns `{items, total}`, newest first by `published_at` (falling back to `created_at`), then `id`; documents of `removed` feeds are hidden from the list and `feed_id` filter but still open by id. Detail exposes only the sanitized `content_html` | [T-010](tickets/T-010-document-read-api.md) |
| 2026-12-17 | T-009 | httpx2 for the feed client (one HTTP library with TestClient). feedparser runs with `sanitize_html=False`: nh3 in `content.py` is the only sanitizer, so `content_raw_html` is as received. `make seed-fixtures` loads `tests/fixtures/feeds` offline as `paused` `fixture://` feeds for `/qa`; the QA stack runs with startup refresh off | [architecture.md](../docs/architecture.md#ingestion-flow), [testing.md](../docs/testing.md) |
| 2026-12-17 | Q-08 | POC ingestion runs on manual refresh (`POST /api/feeds/{id}/refresh`) and on startup for stale feeds; scheduling in M3 | [T-009](tickets/T-009-rss-ingestion.md) |
| 2026-12-17 | T-009 | Refresh refuses `removed` feeds (409), allows `active`/`paused`/`candidate`. Feeds are seeded with `make seed` until T-012. Stub extraction and Blogger backfill deferred to T-017 | [T-009](tickets/T-009-rss-ingestion.md) |
| 2026-12-16 | T-016 | `/orchestrate` runs a ticket from its detected stage to the next gate (plan, QA, merge): unattended between plan and QA with an early stop on new open points; fixes review findings rated "Fix before merge" and "Worth considering"; stage detection as a prose table plus a `status` mode; first real run is T-009 | [T-016](tickets/T-016-orchestrate-skill.md) |
| 2026-12-16 | Workflow | Comment standard: comments only for what code can't show (why, outside constraints, guards on deliberate choices); no restating, narrating or history; docstrings only where the contract isn't obvious. Spec reviewer flags missing guard comments | CLAUDE.md "Code comments", `.claude/skills/multi-review/` |
| 2026-12-16 | D-01, D-08 | Implemented in T-008 as leaned: SQLite with JSON columns; documents store raw HTML, sanitized HTML and plain text (bodies deferred) | [architecture.md](../docs/architecture.md#data-model-v0) |
| 2026-12-16 | Workflow | Build test-first (trial from T-008): the plan lists tests as behaviors, each is seen failing for the right reason before the code, the red run is logged in the ticket; declarations/config exempt. Review in T-008 Lessons before T-016 encodes it | CLAUDE.md step 3, [docs/testing.md](../docs/testing.md) |
| 2026-12-16 | T-008 | Feeds are soft-deleted (`status=removed`, not polled) and their articles kept; `document.feed_id` is `ON DELETE RESTRICT`. Dedupe for feedless documents (M7) deferred: a partial unique index on `dedupe_key WHERE feed_id IS NULL` | [T-008](tickets/T-008-db-setup.md) |
| 2026-12-16 | Workflow | New step 2, plan and refine: before building, the ticket gets a `## Plan` with `### Open points` (ambiguous user-facing behavior, changes or exceptions to earlier decisions and architecture rules), settled with the user, who gives the go-ahead | CLAUDE.md step 2, `.claude/skills/plan-ticket/` |
| 2026-12-16 | Workflow | Manual QA splits into a happy-path `### Walkthrough` the user runs (to understand what was built) and `### /qa checks` Claude runs; frontend skill documents TanStack Query's two Retry paths and the root `notFoundComponent` | CLAUDE.md step 6, [docs/testing.md](../docs/testing.md) |
| 2026-12-15 | T-015 | `/qa` skill runs Manual QA checks on an isolated stack (:8100/:5273, temp DB) with `curl` and Playwright as a frontend dev dependency (headless Chromium, scripts written per run), not an MCP server or T3 preview tools; checks needing taste or real data are marked "needs you" | [docs/testing.md](../docs/testing.md), `.claude/skills/qa/` |
| 2026-12-15 | T-014 | CI (GitHub Actions) runs `make install` + `make check` on PRs and pushes to `main`, then fails if `make gen-api` changes `schema.d.ts`. `UV_LOCKED=1` so a stale `uv.lock` fails like `npm ci`. Node 22; setup-uv pinned to an exact release (no floating major tag) | [docs/testing.md](../docs/testing.md), [T-014](tickets/T-014-ci.md) |
| 2026-12-15 | Workflow | multi-review's spec reviewer skips bookkeeping that `/merge-check` owns (status, decision log, milestone notes, doc sync) | `.claude/skills/multi-review/SKILL.md` |
| 2026-12-15 | Workflow | Manual QA step after review: each ticket gets a `## Manual QA` checklist the user runs in the app; merge-check requires it. T-015 plans a `/qa` skill so Claude runs it | CLAUDE.md, [docs/testing.md](../docs/testing.md), [T-015](tickets/T-015-qa-skill.md) |
| 2026-12-15 | T-006 | Confirms the T-007 frontend choices. TypeScript pinned to 5.9 and ESLint to 9 until openapi-typescript / typescript-eslint / jsx-a11y support newer; code-based TanStack routes; generated `schema.d.ts` committed; frontend included in `make check` | [T-006](tickets/T-006-frontend-scaffold.md), [frontend skill](../.claude/skills/frontend/SKILL.md) |
| 2026-12-15 | T-007 | Frontend conventions (provisional, T-006 confirms): `openapi-typescript` + `openapi-fetch` client, no global state library, no date library, ESLint `react-hooks` + `jsx-a11y` + `react/no-danger`, light mode only, desktop-first | [frontend skill](../.claude/skills/frontend/SKILL.md) |
| 2026-12-14 | Workflow | `merge-check` skill updates tracker/tickets/docs/PR description before merge; a PreToolUse hook blocks PR merges (gh CLI and the T3 merge tool) unless the PR head sha passed it | `.claude/skills/merge-check/`, `.claude/hooks/` |
| 2026-12-14 | Testing | Testing approach accepted: tests vs evals kept separate, real SQLite, no network, fixtures per source quirk, backend `tests/` mirrors src, frontend tests colocated, no coverage target, CI runs `make check` (T-014) | [docs/testing.md](../docs/testing.md) |
| 2026-12-14 | Logging | stdlib `logging` to stdout + rotating file `data/logs/app.log`; anything worth querying (feed errors, LLM usage) lives in the DB, not logs. Implement in T-009 | [docs/architecture.md](../docs/architecture.md#logging) |
| 2026-12-14 | T-005 | `UTCDateTime` column type for all datetimes (SQLite drops tzinfo); `/api/health` returns 503 when unhealthy | From PR #1 review |
| 2026-12-11 | D-09 / T-001 | Tickets as markdown in repo (`planning/`), repo pushed to a GitHub remote | Revisit GitHub Issues once M2 implementation is underway |
| 2026-12-11 | D-02 | Local processes (uv backend + Vite dev server); no containers for now | Ingestion scheduling (Q-08) via in-process scheduler with catch-up on startup |
| 2026-12-11 | D-04 (data layer) | SQLAlchemy 2 + Alembic in repo layer; separate Pydantic schemas at API layer | Assumes SQL DB (D-01 pending) |
| 2026-12-11 | D-04 (FE router) | TanStack Router | |
| 2026-12-11 | D-01 | SQLite; stable fields as columns, evolving data in JSON columns | Vector search later via sqlite-vec / numpy / embedded store; Postgres+pgvector as escape hatch |
| 2026-12-11 | D-03 | uv + ruff + pytest + pyright | |
| 2026-12-11 | D-04 (libs) | httpx, feedparser, trafilatura (fallback), nh3, pydantic-settings, APScheduler | Adjust as we go |
| 2026-12-12 | T-004 | Architecture v0 accepted: sync everywhere (threads for parallel fetch/LLM); user + LLM scores in one `rating` table; suggestions as a query; candidate feeds for link/web docs; prompt_hash + `prompt` table for versioning; Vitest + RTL + MSW for FE | [docs/architecture.md](../docs/architecture.md) |
| 2026-12-11 | Q-12 | "Jev filter" = cheap classifier tier (Jev or similar) for pre-filtering before full LLM | Provider-agnostic |
| 2026-12-19 | D-07 (cheap tier) | OpenAI Decisions API (`gpt-6-luna`, predicate probabilities) for topic relevance | Spike in T-021: all options cost cents, so we picked the one with native 0-1 probabilities and an existing key. Jev / Haiku comparison deferred to M8/M9 feedback |
| 2026-12-20 | T-026 | Parallel work: one worktree per session; a port offset assigned per worktree and kept in its git dir (main checkout keeps :8000/:5173, /qa :8100/:5273); a new worktree gets a snapshot of main's DB, not a shared one | Shared DB rejected: a branch migration would upgrade it under main. `make worktree-init` runs as a T3 setup script |
| 2026-12-21 | T-022 | Article list shows a chip with each article's top topic and its score ("LLM evals 0.86"), from a new `top_topic` on list items; the article page shows every topic score. Scores print with two decimals. Sort toggle Newest \| Top in the URL (`?sort=priority`), Newest stays the default, and it carries across feed links | Which topic matched is worth the API field; T-023 revisits the chip once priority combines criteria |
| 2026-12-22 | T-028 | `/` becomes Suggestions (untriaged, not done, scored only, by priority; no bulk dismiss); All feeds moves to `/feeds`. Row actions are toggle buttons showing the state (save disabled on a dismissed row); undo is a snackbar, shown only where the action removes the row. Article back link is history-back with a Suggestions fallback | Unscored articles predate the scoring cutoff and stay in Feeds. Library nav entry lands with T-029. From review: a list page past the end redirects to the last page; a dismissed article's page shows Dismiss so it can be undismissed. Pattern in the frontend skill |
| 2026-12-22 | T-029 | Library is `/library` with Queue and Done tabs (`?tab=done`). Queue (saved, not done, newest saved first) rows show Save and Done; Done (done, newest done first) rows show Done only; both undo through the snackbar. Rows keep the published date | Dismiss and save-from-Done stay in Feeds and the article page. Revisit row dates if the saved/done order confuses. From QA: Undo replays the move, so an undone unsave or undone comes back at the top of its newest-first tab; accepted (`shortcut:` in `routes/library.tsx`). Undo never offers its own Undo |
