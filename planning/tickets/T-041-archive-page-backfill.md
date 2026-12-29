---
id: T-041
title: "Archive-page backfill for sites without a sitemap"
milestone: —
status: done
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
  archive on the next tick (open point 2). Finished sitemap feeds aren't reset: a relist would refetch every
  page they dropped (undated, short), and no followed feed has a sitemap without posts (probe), so point 3's
  fallback covers feeds listed from now on.
- An archive or index page that 404s is skipped; other fetch failures raise `BackfillFailedError` and retry
  next tick, as sitemaps do (`_fetch_optional`).

### Steps
1. **Archive parsing** (`ingestion/archive.py`, pure, built on `links.page_links`). Tests: the home page's
   archive link is found (path contains `archive`), then the fixed `/archive/` and `/archives/`; a home page without one gives none; links to
   other hosts are ignored; index pages from an archive page are the same-host links that aren't post-shaped,
   minus the home page, `/2007/` and `/2021/5/` (before the cutoff) dropped and `/2022/` and `/2023/1/` kept.
2. **Archive backfill in `IngestionService`** (`services/ingestion.py`, `models/document.py`). Tests (fake
   client, temp DB): a feed with no sitemap whose home page links an archive stores the posts its year pages
   link, with source `archive`, title and date; a post linked straight from the archive page is stored too;
   a pre-cutoff year page isn't fetched; a post already held isn't refetched; a citing article's skipped link
   to a stored post becomes an article link; no sitemap and no archive link → done, unsupported, 409; a 500
   on the archive page → `BackfillFailedError` and the state stays unlisted; an index page 404 is skipped; a
   feed whose sitemap lists posts still uses only the sitemap; a sitemap with no post-shaped URL falls back to
   the archive; the home-page archive link is tried before `/archive/` and `/archives/`.
3. **Migration** (`alembic/versions/`): feeds whose `backfill_state` has `no_sitemap` are reset to `{}`;
   others untouched. Test: upgrade on a temp DB with one `no_sitemap` feed and one done sitemap feed.
3b. **Link service re-matches settled rows** (`services/links.py`, the step 3 migration). Tests: when a
   pending URL resolves to a newly stored article, another article's own-site `skipped` row for that URL
   becomes an article link to it; the migration points an existing `skipped` row whose URL (or URL + `/`)
   is a stored document at it, and leaves a row whose only match is its own document alone.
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
   *Investigated 2026-12-29 (throwaway probe over the 13 followed and 1,213 suggested feeds; reads each
   feed, its sitemaps (first 5), home page, the archive candidates and up to 5 index pages under each, and
   counts post-shaped links found):*

   | Result | Feeds |
   |---|---|
   | Sitemap with post-shaped URLs (T-040 covers) | 794 |
   | Archive finds posts, (a) or (b) | 72 (1 followed: lucumr) |
   | of which (a) home link | 58 (14 only by (a)'s rule... see below) |
   | of which (b) fixed paths | 40 |
   | (a) and (b) both | 26; (a) only 32, (b) only 14 |
   | Unsupported: neither | 311 |
   | Feed fetch failed during the probe | 49 (includes transient failures: thorstenball.com and til.simonwillison.net failed here but read fine in a smaller run) |

   So (c) finds 72, (a) 58, (b) 40. Of the 72, 18 have a sitemap that lists no post-shaped URL (point 3).
   Of the 311 unsupported, 293 are on their own domain (11 github.io, 7 medium.com); 246 list post-shaped
   links on the home page (175 list 10 or more) and 36 link a `page/2`. Followed thorstenball.com is
   unsupported (no sitemap, no archive, no post links on its home page).
   **Revised recommend: (c).** 14 more feeds (24% more) for two extra fetches, once, per sitemap-less feed.
   *Settled 2026-12-29: (c).* Archive pages are the home page's same-host links whose path contains
   `archive`, then `/archive/` and `/archives/`; the first that yields posts or index pages is used.
2. **Which feeds.** (a) Every active feed with no sitemap, existing ones included (the migration resets the
   ones already marked `no_sitemap`), automatically on the poller, like T-040; (b) new feeds automatically,
   existing ones only via the endpoint.
   **Recommend: (a).** Same rule T-040 settled for sitemaps; the reset is what makes lucumr load at all.
   Candidates and paused feeds still only via the endpoint.
   *Settled 2026-12-29: (a).*
3. **A sitemap that lists no post (follows from the probe).** T-040 marks such a feed done with nothing
   stored (`pending` empty); the probe found 18 feeds whose archive would work in that case. (a) An empty
   post list after a full sitemap crawl falls back to the archive, like no sitemap; (b) keep sitemap-only.
   **Recommend: (a).** One condition in the same listing step; the real crawl reads up to 100 sitemaps, so
   it only triggers when the sitemap really has no posts (the probe read 5, so some of its 18 may have
   posts deeper in).
   *Settled 2026-12-29: (a).* A site whose sitemaps list no post-shaped URL is read from its archive.
4. **Follow-up for the unsupported (not this ticket).** 246 of the 311 list posts on their home page, 36
   with `page/2` pagination. (a) File a ticket for home-page and pagination backfill; (b) leave it until a
   followed feed needs it (only thorstenball.com does today, and its home page lists no posts).
   **Recommend: (b).** It's suggested feeds only; Suggestions already scores them from their feed entries.
   *Settled 2026-12-29: (b), documented:* the probe numbers and the home-page/pagination idea go in D-10's
   row, the decision log and `docs/architecture.md`'s backfill section, so it can be picked up when a
   followed feed needs it.
5. **Own-site skipped links to articles stored by the link service (found in step 4).** Backfilling
   lucumr (73 posts) turned two of `/articles/1885`'s four skipped links into articles; the other two
   (`the-final-bottleneck`, `the-center-has-a-bias`) were already stored as `link` documents, fetched
   through other blogs' links (1963, 1971), so backfill skips them as held. 1885's own-site rows stay
   `skipped` because `LinkService._settle` → `DocumentLinkRepo.set_status` updates only `pending` rows
   ("a settled row ... was decided by its linking article and stays"), while T-040's `link_to` makes any
   non-article row for a URL an article once that URL is stored. The DB holds 110 such stale `skipped`
   rows (42 URLs, e.g. hamel.dev's own links to its posts). Options: (a) `_settle` also calls `link_to`
   when it stores an article, plus a data migration repairing the existing rows (exact URL or with `/`);
   (b) leave it, file a ticket; (c) only the repair, no code change.
   **Recommend: (a).** One call in `_settle` and one `UPDATE`; it makes the two link paths follow the same
   rule (T-040's), and without it the ticket's acceptance (1885's four links) can't be met. It changes
   `set_status`'s documented rule for own-site skips, hence asking.
   *Settled 2026-12-29: (a).* Step 3b below.

No architecture exceptions needed.


*Go-ahead 2026-12-29*

## Build log
**Step 1** (2026-12-29): `ingestion/archive.py` (`archive_pages`, `index_pages`) and a `last_is_date` flag on
`sitemap.dated_before` so `/2007/` reads as a year page. Red: `ModuleNotFoundError` for
`blog_aggregator.ingestion.archive`. Deviation: `page_links` normalizes away trailing slashes, so a home link
to `/archive/` is listed as `/archive` (the fixed path then isn't repeated).

**Step 2** (2026-12-29): `IngestionService._backfill_urls` / `_archive_urls`, `DocumentSource.ARCHIVE`,
`{"done": true, "unsupported": true}`, the archive listing stores `"source": "archive"` in `backfill_state`
so the batch loop tags its posts. Red: the archive tests raised `BackfillUnsupportedError` (no archive path
yet) and the old no-sitemap test still saw `no_sitemap`. Choices made while building: a sitemap with no
post-shaped URL and no archive keeps T-040's result (done, empty `pending`), not `unsupported`; the 409
detail now reads "Feed has no sitemap, archive page or Blogger archive" (`schema.d.ts` regenerated).

**Step 3** (2026-12-29): migration `87c9cdc80bc7` resets `no_sitemap` feeds to `{}`. Red: the migration test
saw the `no_sitemap` state unchanged before the revision existed.

**Step 4** (2026-12-29, partial): worktree DB, migration applied, `backfill_by_id(3)` twice: 50 + 23 posts,
2022-11-14 to 2026-09-05, all `archive`, none under 150 words, state `{"done": true, "source": "archive"}`.
thorstenball.com (217) raises `BackfillUnsupportedError`. `/articles/1885`: 2 of 4 lucumr links now
articles; the other 2 blocked on open point 5 (early stop).

**Step 3b** (2026-12-29): `LinkService._settle` calls `link_to` when a URL resolves to an article; the step 3
migration also repoints non-article rows whose URL (or URL + `/`) is another stored document. Red: the
rewritten `test_an_own_site_skip_points_at_the_post_once_another_blogs_link_stores_it` (was
`..._isnt_reused_...`, which pinned the old rule) still saw `skipped`; the migration test saw `skipped`.

**Step 4** (2026-12-29, completed): migration rerun on the worktree DB (downgrade one, upgrade): all four of
`/articles/1885`'s skipped lucumr links are articles (two via backfill, two via the repair); no non-article
row left whose URL is another stored document (was 110).

**Step 5** (2026-12-29): `docs/architecture.md` (feed `backfill_state`, `archive` source, adapters, backfill
section with the probe numbers and the home-page/pagination follow-up, link resolution rule), D-10, two
decision-log rows.

## Review
`/multi-review` of PR #46 (2026-12-29): bugs, ponytail, spec reviewers (no frontend changes).

Fixed:
1. A failing home or index page (403 bot wall, 5xx) raised `BackfillFailedError` and refetched the whole
   listing every tick. Now `_page` skips them; only the archive page itself retries (as sitemaps do).
2. The 100-page cap was per archive candidate; now 100 archive and index fetches per listing in all.
3. A refresh didn't adopt `source=archive` documents, so a feed whose guid isn't the URL would duplicate them.
4. The `archive` substring matched post URLs (`/archives/000123.html`); home links shaped like the feed's
   posts aren't candidates now.
5. An archive path redirecting to (or serving) the home page passed as the archive; it's skipped now, and
   links resolve against the URL after redirects.
6. `link_to` could point a document's link to its own URL at itself; it now skips the document's own rows,
   like the migration.

Dropped: a blog's own links counting as citations if one host ever had two feeds (unlikely, low
confidence); the migration also turning `pending` rows into `article` (`link_to`'s rule, intended) and its
correlated subquery (one-off); reading index pages when the archive page already lists posts (the budget
bounds it).

### Lessons
- The probe was worth it: it changed the archive-discovery answer and surfaced the post-less-sitemap case.
  It should have also counted failure modes (bot walls, soft 404s, redirects), which the review then found.
- Step 4's real-data check caught a pre-existing rule conflict (own-site skips) that tests couldn't: keep a
  real-data verification step in backfill/link tickets.
- Fetching arbitrary same-host pages needs a total budget and a skip-on-failure policy from the start; reuse
  of `_fetch_optional` carried a retry rule sized for a handful of sitemaps.

## Manual QA
Backend only: no frontend code changed. The worktree's `data/app.db` already has the migration and lucumr's
backfill (step 4), so the walkthrough uses it as is.

### Walkthrough
Run `make dev` and `make dev-fe` in this worktree, and open the frontend URL `make dev-fe` prints.
1. [x] Feeds → lucumr (Armin Ronacher's Thoughts and Writings): the list now goes back to November 2022 (73 more posts than before), each with a title and date.
2. [x] Open `/articles/1885` ("Endings and Beginnings"): in its Links list, all four lucumr posts (`the-final-bottleneck`, `the-center-has-a-bias`, `americans-only`, `the-coming-loop`) show as articles you can open, not as skipped links.
3. [x] All feeds (`/feeds`, newest first), a few pages in (2024–2023): older lucumr posts appear among the other feeds' posts from the same months.

### /qa checks
/qa run 2026-12-29 at 3db2918:
/qa run 2026-12-29 at 920e75d (after merging main, which chained the migration after T-037's): checks 1-4 and 6's API half re-run, same results (50, 45, 0; 409; hamel 17 sitemap; doc 200); main's frontend changes were test setup only, so 5 and 6's UI half were not re-run.
1. [x] Fresh QA stack: following `https://lucumr.pocoo.org/feed.atom` and calling `POST /api/feeds/{id}/backfill` returns 200 with `new` > 0; repeated calls reach `done: true` with lucumr's 2022-11+ posts stored (real network). (QA: three calls: `new` 50, 45, 0; state `{"pending": [], "done": true, "source": "archive"}`; 95 `archive` posts, 2022-11-14 to 2026-09-12)
2. [x] Once done, another `POST /api/feeds/{id}/backfill` returns 200 with `new: 0` and returns quickly (no relisting). (QA: 200 `{"feed_id":1,"new":0,"updated":0}` in 0.01 s)
3. [x] Following `https://thorstenball.com/atom.xml` (no sitemap, no archive) and calling backfill returns 409 with detail "Feed has no sitemap, archive page or Blogger archive" (real network). (QA: `HTTP/1.1 409 Conflict`, `{"detail":"Feed has no sitemap, archive page or Blogger archive"}`)
4. [x] A feed with a sitemap (`https://hamel.dev/index.xml`) still backfills from its sitemap: 200, `new` > 0 (real network). (QA: 200 `new` 17, all `source=sitemap`)
5. [x] UI on the QA stack: lucumr's feed page lists the backfilled posts with titles and dates, the oldest from November 2022; no console errors or warnings. (QA: page 5 of 5 ends Feb 9, 2023 · Nov 23, 2022 · Nov 14, 2022; console empty; screens/5-feed.png, 5b-feed-last-page.png)
6. [x] `GET /api/documents/{id}` for a backfilled lucumr post returns 200 with content, and its article page renders the body in the UI. (QA: doc 145 200, "Scaling Mastodon is Impossible", 19,405 chars of HTML; article page renders title, byline Nov 14, 2022 and body; console empty; screens/6-article.png)

Explainer: ~/explainers/2026-12-29-T-041-archive-backfill.html at 920e75d
