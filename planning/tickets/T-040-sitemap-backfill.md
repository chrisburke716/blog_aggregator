---
id: T-040
title: "Sitemap backfill for feeds that only carry recent posts"
milestone: —
status: todo
blocked_by: []
---

## Problem
Backfill only works for Blogger feeds (`POST /api/feeds/{id}/backfill`, else 409). A plain RSS/Atom feed only
carries its latest window, so older posts are never ingested: hamel's posts older than its 20-item window
(carried over from T-017), and lucumr's older posts (feed 3, `generic`). D-10 and `docs/architecture.md`
("`sitemap` ... comes later") already plan a sitemap backfill.

The gap also shows in the link graph. Found 2026-12-27 on `/articles/1885`: it links five older lucumr posts,
but only the one we have (doc 46) is in its Links list. The other four are own-site links to posts not in the
DB, so they're `skipped` with no fetch (T-031 open point 3), and links are extracted once per article. Adding
those posts later wouldn't re-match those rows.

## Goal
A feed whose site has a sitemap can load its whole archive, and links to the posts it adds show up in the
Links / Linked from lists.

## Scope (to settle at /plan-ticket)
- Find the site's sitemap (`/sitemap.xml`, or `Sitemap:` in `/robots.txt`; sitemap indexes followed).
- For each sitemap URL that isn't already a document of the feed: fetch the page once, extract with trafilatura
  (`ingestion/extract.py`, as for stubs and linked articles), keep it if it reads as an article, store a
  document keyed by URL. A later refresh entry for the same URL adopts it rather than duplicating (as candidate
  adoption already does for `source=link` documents).
- Run it the way Blogger backfill runs: resumable cursor in `feed.backfill_state`, continued by the poller each
  tick, at most one request at a time per host.
- After a backfill adds documents, re-match `skipped` own-site links whose URL now matches one (no fetch), so
  the citing articles list them.
- The 2022-11-01 cutoff for automatic LLM work (Q-13) still applies to backfilled posts.

### Open points (draft, with leans)
1. **Which sitemap URLs are posts.** Sitemaps also list tag, archive and about pages. (a) Fetch all and keep
   what extracts as an article (150+ words, like link resolution's `not_article`); (b) also require the URL to
   share a path shape with the feed's entry URLs (e.g. `/YYYY/MM/DD/slug/`). **Lean (b) then (a)**: fewer
   fetches, and the word check still drops what slips through. Measure on hamel and lucumr at planning.
2. **`published_at`.** (a) trafilatura's page date, else the sitemap's `lastmod`, else undated; (b) trafilatura
   only. **Lean (a)**, but check `lastmod` against real post dates first: many sites set it to the build date.
3. **Detection.** Run it for every `generic` feed whose site has a sitemap, or only on request. **Lean: the
   endpoint for any feed with a sitemap, the poller only for feeds you've started** (an archive can be hundreds
   of pages; check the size on the test feeds).
4. **Re-matching skipped links.** Re-match only own-site `skipped` rows, or every unresolved row by URL. **Lean:
   own-site only**; other `skipped` rows are skip-list hits that shouldn't change.

## Out of scope
- Crawling archive pages for sites without a sitemap.
