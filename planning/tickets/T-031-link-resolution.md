---
id: T-031
title: "Link resolution: linked articles and candidate feeds (backend ingestion)"
milestone: M7
status: todo
blocked_by: [T-030]
---

## Goal
Turn links in followed-feed articles into documents, so linked articles can be suggested. First-order only:
links are taken from articles of followed (`active`) feeds, never from linked articles.

## Scope
- `document_link` table: `from_document_id`, `url` (normalized), `status` (`article` | `no_feed` |
  `not_article` | `skipped` | `failed`), `target_document_id` (nullable). Links to the article's own site are
  stored too.
- Resolution per distinct URL, never fetched twice (a URL already resolved anywhere is reused):
  1. Already a document (any feed, by URL): record the edge only.
  2. Domain on the skip list (from T-030): `skipped`.
  3. Fetch the page. No `<link rel="alternate">` feed: `no_feed`, ignored. Under 150 words extracted:
     `not_article`.
  4. Otherwise get or create the feed (`status=candidate`, not polled) and create the document with
     `source=link` and `feed_id` set to it. Content from the feed entry if the URL is in the feed, else the
     trafilatura extract.
- Runs in the poller after refresh, on new followed-feed articles; plus a backfill over the scope chosen in T-030.
  Polite fetching: a thread pool limited per host, the existing HTTP client.
- Linked articles are scored whatever their date (exception to the 2022-11-01 cutoff, Q-13, for `source=link`).
  A recent link is already a sign the article matters.
- Following a candidate feed (existing `POST /api/feeds` flips it to `active`): feed ingestion must match
  existing documents by URL as well as dedupe key, or a linked article and its feed entry (guid key) duplicate.
  Once followed, its articles become eligible for link extraction.

## Out of scope
- Links from linked articles (second order). Feedless documents (non-feed links are ignored, so the partial
  unique index in architecture.md "Sketched, not built" isn't needed). LLM link classification. Declining
  suggested feeds (Q-11, deferred).

## Open points (settle in /plan-ticket)
- Feed discovery on the page only, or also the site root and common paths (`/feed`, `/rss.xml`) when the page
  has no `<link rel="alternate">`. Recommend page then site root, no path guessing. T-030 measured it: 14 of 115 `no_feed` hosts advertise a feed at `/`, about 8 of them real blogs.
- `published_at` for a linked article not in its feed: trafilatura's date, else undated.

## Carried over
From T-030 (settled 2026-12-23; numbers and reasoning in T-030 `## Findings`):
- Backfill scope: every followed-feed article from 2022-11-01 on (~1,800 URLs to fetch, ~380 linked
  articles), then new articles at each poll (~34 linked articles a month).
- Skip list (a domain and its subdomains): `wikipedia.org`, `gist.github.com`, `github.com`, `huggingface.co`,
  `arxiv.org`, `doi.org`, `dl.acm.org`, `aclanthology.org`, `usenix.org`, `googleusercontent.com`,
  `substackcdn.com`, `x.com`, `twitter.com`, `t.co`, `linkedin.com`, `youtube.com`, `youtu.be`. Add
  `news.ycombinator.com`, `lobste.rs`, `archive.is`, `pypi.org`, `bsky.app`, `amazon.com` and
  `scholar.google.com` if site-root discovery is built.
- Path rules: skip `.png .jpg .jpeg .gif .webp .svg .pdf .mp4 .zip`; reject an empty path, `/`, or a path
  ending in `/blog` (homepages and blog indexes pass the feed + 150-word test).
- Expect ~21% `article` after the skip list, and ~75% of those to be real posts. Recheck with
  `planning/spikes/t030_links.py --no-skip`.
