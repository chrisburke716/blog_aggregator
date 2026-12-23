---
id: T-030
title: "Spike: link volume and LLM cost of linked articles"
milestone: M7
status: in-progress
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

## Plan
Nothing here is user-visible: no app code, migration or stored data. The output is numbers in `## Findings`.

1. **Spike script** `planning/spikes/t030_links.py`, run with `uv run --project backend python ...` so it reuses
   the app's own `normalize_url`, `feed_links`, `extract` and HTTP client (the same rules T-031 will use). It
   reads a copy of `data/app.db` (copied to the scratchpad first; opened read-only) and prints its numbers as
   Markdown.
   - Links: `<a href>` from `content_html` of documents in `active` feeds with `published_at >= 2022-11-01`,
     resolved against the article URL, http(s) only, fragments dropped, normalized. Per article: count, then
     mean/median/p90. Distinct URLs, distinct external domains, links to the article's own site, and links
     that are already a document (by normalized URL).
   - Resolution sample: a fixed-seed random sample of 200 distinct external URLs not already documents,
     fetched with 8 threads and the app client's timeouts. Each gets one of T-031's statuses: `article`
     (feed advertised + 150+ words), `no_feed`, `not_article`, `failed`. Hit rate overall, and per domain
     (domains with 3+ links in the full set), to propose the skip list (social, video, code hosts, docs,
     shops, paywalls).
   - Volume: linked articles for (a) all post-cutoff articles, (b) the last 12 months, (c) going forward per
     month from the last 3 months' rate, as distinct external URLs × the sample hit rate. Fetches needed and
     rough run time from the measured mean fetch time.
   - Cost: word counts of the extracted `article` pages give text length. Scoring at ~2k tokens/article on
     `gpt-6-luna` (T-021's measured shape); summaries at full text (capped at T-021's 8k chars, plus a
     ~300-token output) on `gpt-6-luna` and `gpt-6-terra`, with prices looked up when the step runs.
   - Verification: no tests (throwaway, not app code; it lives under `planning/` so `make check` and the
     QA-staleness rule ignore it). Instead the run log checks the counts by hand on 3 articles.
2. **Findings**: run it, write `## Findings` (numbers, proposed skip list, sample notes such as feeds only
   found at the site root, which answers T-031's discovery open point), and a recommended backfill scope.
   Settled with the user (at the QA gate), then recorded in the decision log and T-031's `## Carried over`.

### Open points
1. **Where the script lives.** (a) committed under `planning/spikes/`, outside lint, tests and CI;
   (b) not committed, the ticket holds only the numbers. **Recommend (a):** T-031 can rerun it to check the
   skip list, and it costs nothing in `make check`.
2. **Live fetches.** The sample fetches 200 real pages from your machine (one request each, ~1-2 min).
   Options: 200 (hit rate ±7 pts at 95%), 100 (±10), 400 (±5). **Recommend 200:** enough to choose a scope
   and a skip list; T-031 resolves the rest anyway.

No architecture exceptions needed: the script reads a copy of the DB and writes nothing.
