---
id: T-041
title: "Archive-page backfill for sites without a sitemap"
milestone: —
status: todo
blocked_by: [T-040]
---

## Problem
T-040's backfill reads a site's sitemap. lucumr (feed 3) has none (`/sitemap.xml` and `/robots.txt` 404 on
2026-12-28), so its older posts still never load, and the case that motivated T-040 stays open: `/articles/1885`
links five older lucumr posts, only one of which is in the DB, so four sit as `skipped` links.

## Scope (to settle at /plan-ticket)
- Find posts from an archive page instead (lucumr has `/archive/` and per-year pages like `/2007/`).
- Reuse T-040's path-shape filter, page fetch and extraction, the 2022-11-01 cutoff and the link re-match.
- Decide how to find the archive page (fixed paths like `/archive/`, or links on the home page) and which
  feeds it runs for.

## Carried over
- From T-040 (2026-12-28): sitemap backfill stores only posts dated from 2022-11-01, drops undated pages
  (if T-040's open point 4 settles that way), and re-matches links by exact URL. Keep the same rules here.
