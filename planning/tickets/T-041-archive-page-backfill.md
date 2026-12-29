---
id: T-041
title: "Archive-page backfill for sites without a sitemap"
milestone: —
status: in-progress
blocked_by: []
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
- From T-040 (2026-12-28): sitemap backfill stores only posts dated from 2022-11-01, drops undated pages, and re-matches links by exact URL. Keep the same rules here.

## Plan
The archive becomes a second source for the generic backfill T-040 built: when a site has no sitemap,
`_backfill_sitemap` lists post URLs from its archive page instead, then runs the same `pending` loop (50 page
fetches per tick, `_sitemap_post`'s extraction, 150-word and 2022-11-01 rules, undated pages dropped,
`link_to` re-match by exact URL). Only the listing step is new.

What lucumr shows (checked 2026-12-29): the home page links `/archive/`; `/archive/` links only year and month
index pages (`/2026/`, `/2026/12/`), no posts; `/2026/` links its 40 posts. So the archive is read two levels
deep: the archive page, then the index pages it links.

User-visible: lucumr's posts from 2022-11-01 appear in All feeds, its feed page and Library over the next
ticks, get scored and have their links extracted; `/articles/1885`'s four `skipped` lucumr links become
articles. `POST /api/feeds/{id}/backfill` works for a sitemap-less feed with an archive. No frontend change.

Technical choices made here (not open points):
- **Index pages:** from the archive page, post-shaped links (T-040's `path_shape` filter against the feed's
  own URLs) go to `pending`; every other same-host link is an index page, read once for its post-shaped
  links, unless its path dates it before 2022-11 (a trailing year segment counts here: `/2007/` is a year
  page, not a slug). At most `MAX_SITEMAPS` (100) index pages. No deeper crawl.
- **Source value:** stored posts get a new `DocumentSource.ARCHIVE` (`archive`), so the two backfills stay
  tellable apart; `str_enum` needs no migration for it.
- **State:** no sitemap and no archive page → `{"done": true, "unsupported": true}` (was `no_sitemap`), still
  a 409 from the endpoint. A data migration resets feeds stored as `no_sitemap` to `{}` so they try the
  archive on the next tick (see open point 2).
- An archive or index page that 404s is skipped; other fetch failures raise `BackfillFailedError` and retry
  next tick, as sitemaps do (`_fetch_optional`).

### Steps
1. **Archive parsing** (`ingestion/archive.py`, pure, built on `links.page_links`). Tests: the home page's
   archive link is found (`/archive/`, and per open point 1); a home page without one gives none; links to
   other hosts are ignored; index pages from an archive page are the same-host links that aren't post-shaped,
   minus the home page, `/2007/` and `/2021/5/` (before the cutoff) dropped and `/2022/` and `/2023/1/` kept.
2. **Archive backfill in `IngestionService`** (`services/ingestion.py`, `models/document.py`). Tests (fake
   client, temp DB): a feed with no sitemap whose home page links an archive stores the posts its year pages
   link, with source `archive`, title and date; a post linked straight from the archive page is stored too;
   a pre-cutoff year page isn't fetched; a post already held isn't refetched; a citing article's skipped link
   to a stored post becomes an article link; no sitemap and no archive link → done, unsupported, 409; a 500
   on the archive page → `BackfillFailedError` and the state stays unlisted; an index page 404 is skipped; a
   feed with a sitemap still uses only the sitemap.
3. **Migration** (`alembic/versions/`): feeds whose `backfill_state` has `no_sitemap` are reset to `{}`;
   others untouched. Test: upgrade on a temp DB with one `no_sitemap` feed and one `done` sitemap feed.
4. **Verify on real data** (worktree DB): run the backfill for lucumr (feed 3), check its 2022-11+ posts load
   and `/articles/1885`'s four lucumr links are articles.
5. **Docs:** `docs/architecture.md` (backfill section, `archive` source, `unsupported` state), D-10 note,
   decision-log row.

### Open points
1. **How to find the archive page.** (a) A link on the home page whose path contains `archive` (lucumr:
   `/archive/`); (b) fixed guesses: `/archive/`, `/archives/`; (c) both: home-page link first, then the
   guesses.
   **Recommend: (a).** It finds lucumr's and needs no guessing; a site whose archive path doesn't say
   "archive" (`/posts/`) is missed either way. (c) costs two extra 404s per sitemap-less feed for sites that
   have an archive at a fixed path but don't link it, which is rare.
2. **Which feeds.** (a) Every active feed with no sitemap, existing ones included (the migration resets the
   ones already marked `no_sitemap`), automatically on the poller, like T-040; (b) new feeds automatically,
   existing ones only via the endpoint.
   **Recommend: (a).** Same rule T-040 settled for sitemaps; the reset is what makes lucumr load at all.
   Candidates and paused feeds still only via the endpoint.

No architecture exceptions needed.
