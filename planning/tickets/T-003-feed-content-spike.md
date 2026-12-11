---
id: T-003
title: "Spike: sample feed content"
milestone: M0
status: done
blocked_by: []
---

## Goal
Answer storage/ingestion questions with real data before committing to D-01, D-04, D-08.

## Feeds
- https://muratbuffalo.blogspot.com/ — mixed topics, good relevance test case
- https://hamel.dev/ — evals-focused, good contrast

## Questions
- Does each feed include full article content or a truncated summary? (determines need for full-text extraction)
- Article size distribution in chars / tokens. Any near the 100k-token cap?
- How far back does each feed go? (backfill strategy if the feed only exposes the last N items)
- Content format: HTML quality, images, code blocks — what rendering will need
- Stable unique IDs available (guid/link) for dedupe?

## Acceptance
- [ ] Short findings section appended to this ticket
- [ ] D-04 (extraction lib) and D-08 (content format) updated in TRACKER

## Findings (2026-12-11)
Sampled both feeds with a throwaway script (feeds fetched 2026-12-11).

**muratbuffalo (Blogger, Atom)**
- Full article HTML in `<content>`. No extraction needed.
- Feed returns at most 150 entries per request, but reports `totalResults` = 853. Backfill = paginate with
  `?start-index=N&max-results=150`. Covers the full archive, back to the first post.
- Text size: median ~6.4k chars, p90 ~13k, max 23k chars (~6k tokens). HTML up to ~100 KB (inline images).
- Stable guid (`tag:blogger.com,...post-<id>`). Images in most posts; no code blocks.

**hamel.dev (Quarto, RSS 2.0)**
- Only the latest **20** items (back to 2024-06). Older posts need another source: `sitemap.xml` has 231 URLs.
- 12/20 items have full content in `content:encoded`, up to 116k chars of text (~29k tokens), HTML up to ~190 KB.
  Has code blocks and images.
- **8/20 items are link-out stubs** (posts published elsewhere): a one-line description, and **both `link` and
  `guid` are just `https://hamel.dev/`**. So:
  - Dedupe can't rely on guid/link alone. Fall back to a hash of (feed, title, published date) when guid/link
    isn't unique to the item.
  - The real article URL isn't in the feed. We'd have to find it from the site listing page, or store the item
    as a stub.

**Conclusions**
- Sizes are well under the 100k-token cap. No chunking needed for storage. Any DB option handles this easily.
- Full-text extraction (trafilatura) is needed as a **fallback** for truncated items, not the main path.
- Ingestion needs per-source quirk handling: pagination-based backfill (Blogger), sitemap-based backfill
  (Quarto/others), and stub detection. Make the ingestion service pluggable per feed type from the start.
- Content format (D-08): store the raw HTML from the feed plus a cleaned/sanitized HTML copy for display, plus
  plain text for LLM input and search. Markdown isn't needed yet.
