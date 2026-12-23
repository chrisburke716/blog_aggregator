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
   Settled with the user (at the QA gate), then recorded in the decision log and T-031's `## Review
`/multi-review` 2026-12-23 (bugs, ponytail, spec; no frontend changes).

Fixed:
- Summary-cost deviation from the plan's 8k cap is now logged, with the capped figure shown. [bugs, ponytail, spec]
- Volume table now shows real posts at ~75% precision next to the raw hit count. [ponytail, spec, bugs]
- Site-root discovery: measured (14 of 115 `no_feed` hosts), which answers what plan step 2 promised. [spec]
- (b)/(c) cutoffs compared `isoformat()`'s `T` against SQLite's space format; they now use the stored
  format. [bugs, ponytail]
- `except Exception` hid script bugs as `failed`; it now catches only HTTP errors. [bugs]
- `site()` now uses `urlsplit().hostname`. [ponytail]
- Docstring: `sqlite3 .backup` (keeps WAL rows) instead of `cp`. [bugs, ponytail]
- `--no-skip` switch, so the skip list can be rechecked as open point 1 intended. [spec]
- Fetch time comes from the sample's wall clock, not mean ÷ 8; the gap between (c) and (b) is explained. [bugs]

Dropped:
- `site()` treats subdomains as other sites (`blog.x.com` → `x.com`). It barely moves counts that only feed
  a ratio, and T-031 stores own-site links anyway. [bugs, low]
- `normalize_url` keeps http vs https as different URLs. That is app dedupe behavior, outside this spike;
  T-031 can decide whether resolution maps them together. [bugs, low]
- Crashes on empty inputs: a throwaway script over a known DB. [bugs, low]

### Lessons
- Run the false-positive check (what do the "hits" actually look like?) before writing the findings, not
  after: run 1's Wikipedia hits and run 2's homepages both came from reading the hit list.
- A cost estimate that departs from the plan's assumption needs a Build log line at the time; three
  reviewers caught the same miss.
- The plan promised to answer a neighbour ticket's open point. Plans should list those promises as explicit
  checks, so they aren't dropped while writing up.

## Manual QA
Nothing to run in the app: the change is a planning script and findings, and the app behaves exactly as before.
So there's no `/qa` run and no explainer. The one user step is the decision the ticket's Output asks for.

### Walkthrough
1. [ ] Read `## Findings` and settle the backfill scope for T-031 (recommended: all post-cutoff, then going
   forward; page then site-root discovery; the skip list and path rules as proposed). Expected: an answer
   recorded under "Scope", then a decision-log row and T-031 `## Carried over`.

### /qa checks
None: nothing to run.

## Carried over`.

### Open points
1. **Where the script lives.** (a) committed under `planning/spikes/`, outside lint, tests and CI;
   (b) not committed, the ticket holds only the numbers. **Recommend (a):** T-031 can rerun it to check the
   skip list, and it costs nothing in `make check`.
   *Settled 2026-12-23: (a), `planning/spikes/t030_links.py`.*
2. **Live fetches.** The sample fetches 200 real pages from your machine (one request each, ~1-2 min).
   Options: 200 (hit rate ±7 pts at 95%), 100 (±10), 400 (±5). **Recommend 200:** enough to choose a scope
   and a skip list; T-031 resolves the rest anyway.
   *Settled 2026-12-23: 200.*

No architecture exceptions needed: the script reads a copy of the DB and writes nothing.

*Go-ahead 2026-12-23*

## Build log
**Step 1** Script `planning/spikes/t030_links.py`. No red run: throwaway script with no tests, as planned. Checked by
hand on 3 murat articles from March 2026: a regex count of their `<a href>`s (2, 9, 8) matches the script's distinct
links. First run (200 URLs from
everything still to resolve): 10% `article`, but 8 of those 20 were Wikipedia (it advertises a recent-changes
feed and passes 150 words) and 1 a GitHub gist. Image CDNs (`blogger.googleusercontent.com`,
`substackcdn.com`) carried 1,235 links, all `no_feed`. Deviation: I added the proposed skip list and a
non-HTML-path filter to the script, then resampled 200 from what was left (a second 200 fetches, 35 s), so
the hit rate measures what T-031 will actually fetch.

**Step 2** Findings written below from run 3 (run 2 plus the review fixes: the site-root check and
wall-clock fetch time; same seed, same 42 hits). Prices looked up 2026-12-23. Deviation: summaries are priced
on full uncapped text (the plan said T-021's 8k-char cap). Uncapped is the conservative choice, and both
figures are shown. The backfill scope is settled with the user at the QA gate.

## Findings
Data: worktree copy of `data/app.db`, 2026-12-23. 525 articles from `active` feeds published on or after
2022-11-01 with content (6 more have no `content_html`).

### Links
- Per article: mean 15.7, median 10, p90 33; 5 articles have none.
- 1,925 links to the article's own site, 6,314 external. 5,698 distinct external URLs on 1,067 domains. Only
  **9 are already documents**: the followed feeds barely link to each other.
- Top domains by links: arxiv.org 866, blogger.googleusercontent.com 789, github.com 653, substackcdn.com 446,
  x.com 301, en.wikipedia.org 262, youtube.com 191, huggingface.co 111, twitter.com 105, doi.org 100.
- The skip list plus a non-HTML-path filter removes **3,880 of the 5,689** URLs to resolve (68%), leaving 1,809.

### Proposed skip list (matches subdomains)
| Why | Domains |
|---|---|
| False positive: feed + 150 words, not a blog post | `wikipedia.org`, `gist.github.com` |
| Papers | `arxiv.org`, `doi.org`, `dl.acm.org`, `aclanthology.org`, `usenix.org` |
| Code and models | `github.com`, `huggingface.co` |
| Image CDNs | `googleusercontent.com`, `substackcdn.com` |
| Social and video | `x.com`, `twitter.com`, `t.co`, `linkedin.com`, `youtube.com`, `youtu.be` |

Plus a path filter: `.png .jpg .jpeg .gif .webp .svg .pdf .mp4 .zip`. In run 1, every skipped domain with 4+
samples was 100% `no_feed`/`failed` (except Wikipedia, 8 of 8 false hits). `bsky.app`,
`news.ycombinator.com`, `amazon.com` and `scholar.google.com` were also `no_feed` in run 2, but on fewer
links. Add them, plus `lobste.rs`, `archive.is` and `pypi.org`, which only "pass" through a site-root feed
(below). To recheck the list, run the script with `--no-skip`.

### Resolution sample (run 3: 200 of the 1,809 non-skipped URLs, seed 30)
- `article` **42 (21%, ±6 pts)**, `no_feed` 141 (70%), `not_article` 8 (4%), `failed` 9 (4%).
- 200 URLs take 16-35 s on 8 threads (two runs).
- Precision: about 10 of the 42 hits are not blog posts: homepages or blog indexes (`will62794.github.io`,
  `dubroy.com/blog`, `daisyui.com`, `scattered-thoughts.net`), docs (`platform.openai.com/docs`,
  `aider.chat/docs`), a forum thread, a mailing-list post and an Amp thread page. **For T-031:** reject
  URLs whose path is empty, `/` or ends in `/blog`; that alone drops 4 of them. Expect ~75% of `article`
  hits to be real posts.
- Site root (T-031's discovery open point): of 115 `no_feed` hosts, **14 advertise a feed at `/`**. About 8
  are real blogs (`answer.ai`, `emptysqua.re`, `epoch.ai`, `hamel.dev`, `hillelwayne.com`, `lethain.com`,
  `sunshowers.io`, `foundation.tlapl.us`). The rest are aggregators or project sites (`news.ycombinator.com`,
  `lobste.rs`, `archive.is`, `pypi.org`, `mlflow.org`, `pytorch.org`). A root fallback would add roughly
  +4 pts of hits (not measured end to end), provided the aggregators are skip-listed. `anthropic.com`,
  `openai.com` and `brooker.co.za` advertise no feed on the page or at the root.
- Extracted article text: mean 3,011 words, median 1,458.

### Volume (URLs left after the skip list × 21%; real posts at ~75% of hits)
| Option | Fetches | Linked articles (real posts) | Fetch time (8 threads) |
|---|---|---|---|
| (a) all post-cutoff | 1,809 | ~380 (~285) | ~2-5 min |
| (b) last 12 months | 1,013 | ~213 (~160) | ~1-3 min |
| (c) going forward | ~163 / month | ~34 (~25) / month | seconds per poll |

Candidate-feed fetches (one per new site, for entry content) add at most one fetch per hit. (c) runs at
twice (b)'s monthly average because feeds only expose their latest entries: Simon Willison's feed holds 44
articles from the last 91 days and the same 44 for the year. So (a) and (b) cover only what feeds still
carry, and the 3-month rate is the better forward estimate.

### Cost
Prices (2026-12-23): Decisions API `gpt-6-luna` $0.042 in / $0 out (T-021); chat `gpt-6-luna` $0.10 / $0.50;
`gpt-6-terra` $1 / $5 per 1M tokens. The model ID is listed as **`gpt-6.1-terra`**, so T-024 should check
the ID. Scoring: ~2k tokens per article (T-021's capped shape). Summaries: full text, uncapped
(3,011 words ≈ 4k tokens + ~300 prompt in, ~300 out), so ~$0.0006 per article on Luna and ~$0.006 on Terra.
With T-021's 8k-char cap (~2.3k in), summaries cost about 65% of the figures below.

| Option | Scoring (Decisions, Luna) | Summaries, Luna | Summaries, Terra |
|---|---|---|---|
| (a) ~380 | $0.03 | $0.22 | $2.20 |
| (b) ~213 | $0.02 | $0.12 | $1.24 |
| (c) ~34 / month | $0.003 / month | $0.02 / month | $0.20 / month |

### Recommended backfill scope for T-031
**(a) all post-cutoff, then (c) going forward.** Even with Terra summaries for every linked article it
costs under $3 once and ~$0.20/month, and the fetches take minutes. Neither cost nor time separates the
options, so take the most suggestions. Ship T-031 with the skip list and path filter above, plus the
homepage/`/blog` path rule. For discovery, use the page then the site root (T-031's lean), with the
aggregators added to the skip list.

*Scope: pending the user's answer at the QA gate.*

## Review
`/multi-review` 2026-12-23 (bugs, ponytail, spec; no frontend changes).

Fixed:
- Summary-cost deviation from the plan's 8k cap is now logged, with the capped figure shown. [bugs, ponytail, spec]
- Volume table now shows real posts at ~75% precision next to the raw hit count. [ponytail, spec, bugs]
- Site-root discovery: measured (14 of 115 `no_feed` hosts), which answers what plan step 2 promised. [spec]
- (b)/(c) cutoffs compared `isoformat()`'s `T` against SQLite's space format; they now use the stored
  format. [bugs, ponytail]
- `except Exception` hid script bugs as `failed`; it now catches only HTTP errors. [bugs]
- `site()` now uses `urlsplit().hostname`. [ponytail]
- Docstring: `sqlite3 .backup` (keeps WAL rows) instead of `cp`. [bugs, ponytail]
- `--no-skip` switch, so the skip list can be rechecked as open point 1 intended. [spec]
- Fetch time comes from the sample's wall clock, not mean ÷ 8; the gap between (c) and (b) is explained. [bugs]

Dropped:
- `site()` treats subdomains as other sites (`blog.x.com` → `x.com`). It barely moves counts that only feed
  a ratio, and T-031 stores own-site links anyway. [bugs, low]
- `normalize_url` keeps http vs https as different URLs. That is app dedupe behavior, outside this spike;
  T-031 can decide whether resolution maps them together. [bugs, low]
- Crashes on empty inputs: a throwaway script over a known DB. [bugs, low]

### Lessons
- Run the false-positive check (what do the "hits" actually look like?) before writing the findings, not
  after: run 1's Wikipedia hits and run 2's homepages both came from reading the hit list.
- A cost estimate that departs from the plan's assumption needs a Build log line at the time; three
  reviewers caught the same miss.
- The plan promised to answer a neighbour ticket's open point. Plans should list those promises as explicit
  checks, so they aren't dropped while writing up.

## Carried over
None yet: once the scope is settled, the skip list, path rules and scope go into T-031's `## Review
`/multi-review` 2026-12-23 (bugs, ponytail, spec; no frontend changes).

Fixed:
- Summary-cost deviation from the plan's 8k cap is now logged, with the capped figure shown. [bugs, ponytail, spec]
- Volume table now shows real posts at ~75% precision next to the raw hit count. [ponytail, spec, bugs]
- Site-root discovery: measured (14 of 115 `no_feed` hosts), which answers what plan step 2 promised. [spec]
- (b)/(c) cutoffs compared `isoformat()`'s `T` against SQLite's space format; they now use the stored
  format. [bugs, ponytail]
- `except Exception` hid script bugs as `failed`; it now catches only HTTP errors. [bugs]
- `site()` now uses `urlsplit().hostname`. [ponytail]
- Docstring: `sqlite3 .backup` (keeps WAL rows) instead of `cp`. [bugs, ponytail]
- `--no-skip` switch, so the skip list can be rechecked as open point 1 intended. [spec]
- Fetch time comes from the sample's wall clock, not mean ÷ 8; the gap between (c) and (b) is explained. [bugs]

Dropped:
- `site()` treats subdomains as other sites (`blog.x.com` → `x.com`). It barely moves counts that only feed
  a ratio, and T-031 stores own-site links anyway. [bugs, low]
- `normalize_url` keeps http vs https as different URLs. That is app dedupe behavior, outside this spike;
  T-031 can decide whether resolution maps them together. [bugs, low]
- Crashes on empty inputs: a throwaway script over a known DB. [bugs, low]

### Lessons
- Run the false-positive check (what do the "hits" actually look like?) before writing the findings, not
  after: run 1's Wikipedia hits and run 2's homepages both came from reading the hit list.
- A cost estimate that departs from the plan's assumption needs a Build log line at the time; three
  reviewers caught the same miss.
- The plan promised to answer a neighbour ticket's open point. Plans should list those promises as explicit
  checks, so they aren't dropped while writing up.

## Carried over`.
