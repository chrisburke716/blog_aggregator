---
id: T-032
title: "API: links on articles, candidate feeds, suggestions from links"
milestone: M7
status: done
blocked_by: []
---

## Goal
Expose linked articles and candidate feeds to the frontend.

## Scope
- `GET /api/documents/{id}` gains `links` (articles this one links to) and `linked_from` (articles linking to
  it), each as `DocumentSummary` with its feed. Only resolved article links.
- `DocumentSummary` carries its feed's status, so the UI can mark a suggestion from a feed you don't follow.
- Article list: Suggestions and Library include linked articles; All feeds (`/feeds`) shows followed feeds
  only (changes T-010's rule, which hides only removed feeds). A candidate feed's page lists its articles.
- Candidate feeds: `GET /api/feeds?status=candidate` (or a sibling route), each with counts: articles, saved,
  and distinct followed feeds citing it. Sorted by saved, then citations. `GET /api/feeds/{id}` works for a
  candidate feed so its page can load.
- Follow: the existing `POST /api/feeds` with the candidate's URL (already flips `candidate` to `active`).

## Out of scope
- Graph endpoint (T-034). Declining a candidate feed (Q-11, deferred).

## Carried over
From T-031 (merged 2026-12-23):
- Linked articles (`source=link`, in `candidate` feeds) currently show in All feeds and its total: this
  ticket's "All feeds shows followed feeds only" removes them (settled in T-031's open point 4).
- `document_link` rows: `status=article` with `target_document_id` are the edges for `links` (by
  `from_document_id`) and `linked_from` (by `target_document_id`, indexed). Other statuses are never shown.
- A candidate feed has `title` and `site_url` from its feed, but `last_fetched_at` null (never polled).


## Plan
Backend only, plus one line in the All feeds route so it stops showing linked articles as soon as this merges.
Resolves nothing open: Q-11 (declining candidates) stays deferred.

1. **Feed status on list items.** `DocumentSummary` gains `feed_status` (`AliasPath("feed", "status")`, null for
   a feedless document). Files: `api/schemas/document.py`. Tests: a list item and the detail of a linked article
   carry `feed_status: candidate`; a followed feed's article carries `active`.
2. **`followed` list filter.** `GET /api/documents?followed=true` keeps only articles of followed feeds (not
   `candidate`, not `removed`); `followed=false` only candidates' articles. Unset, the list hides only removed
   feeds' articles as now, so Suggestions and Library include linked articles and `feed_id=<candidate>` lists a
   candidate feed's articles. `total` follows the filter. Files: `repos/document.py` (`_filtered`),
   `services/document.py`, `api/routers/documents.py`, `frontend/src/routes/allFeeds.tsx` (pass
   `followed: true`), `make gen-api`. Tests: repo: `followed=true` leaves out a candidate's article and keeps a
   paused feed's; `followed=false` keeps only the candidate's; count matches. API: `?followed=true` filters
   items and total; Suggestions filters still return a scored linked article; `feed_id=<candidate>` lists its
   articles. FE: the All feeds page requests `followed=true`.
3. **`links` and `linked_from` on the detail.** `DocumentLinkRepo.targets(document_id)` (documents this one
   links to, in link order) and `.sources(document_id)` (documents linking to it, newest first): only
   `status=article` rows, distinct documents, never the document itself, removed feeds' documents left out (the
   same rule as the list), feed loaded with the query. `DocumentService.links(document)` returns both; the
   router fills `DocumentDetail.links` / `.linked_from` (lists of `DocumentSummary`), as it fills `scores`.
   Files: `repos/link.py`, `services/document.py`, `api/schemas/document.py`, `api/routers/documents.py`.
   Tests: repo: targets come in link order, skip non-`article` rows, dedupe two URLs that resolved to one
   document, leave out a self-link and a removed feed's document; sources newest first. API: the detail of a
   followed article lists its linked article in `links` with its feed title and `feed_status`; the linked
   article's detail lists the citing article in `linked_from`; an article without links has two empty lists.
4. **Candidate feeds list.** `GET /api/feeds/candidates`: every `candidate` feed with `articles` (its
   documents), `saved` (its documents with `triage=saved`) and `cited_by` (distinct followed feeds with an
   article linking to one of its documents), sorted by saved, then cited_by, then articles, all descending,
   then id. Unpaginated, like `GET /api/feeds` (~300 today, growing by tens a month). One grouped query in
   `FeedRepo.candidates_with_counts()`; `FeedService.list_candidates()`; schema `CandidateFeedResponse`
   (`FeedResponse` + the three counts). Files: `repos/feed.py`, `services/feed.py`, `api/schemas/feed.py`,
   `api/routers/feeds.py`. Tests: repo: counts on a candidate with two articles, one saved, linked from two
   articles of one followed feed and one of another (cited_by 2) and one of a removed feed (not counted);
   a candidate with no saves sorts after one with a save; active and removed feeds are not listed. API: the
   route returns the counts and order, and isn't swallowed by `/feeds/{feed_id}`.
5. **`GET /api/feeds/{id}`.** Any status (a candidate or a removed feed opens by id, like documents); 404 for
   an unknown id. `FeedService.get(feed_id)` raising `FeedNotFoundError`. Files: `services/feed.py`,
   `api/routers/feeds.py`. Tests: service: get returns a candidate, raises for an unknown id. API: 200 with a
   candidate's fields, 404 for an unknown id.
6. **Follow.** Nothing to build: `POST /api/feeds` with a candidate's URL flips it to `active` and refreshes,
   and refresh matches the linked article by URL (T-031,
   `test_following_a_candidate_updates_its_linked_article_instead_of_duplicating_it`). One API test: following
   a candidate returns 200 `active`, after which it leaves `/feeds/candidates` and its article shows under
   `followed=true`.
7. **Docs.** architecture.md "API conventions": the `followed` filter, links on the detail, the candidates route
   and `GET /api/feeds/{id}`; the removed-only hiding rule now reads "hidden from the list and the `feed_id`
   filter; All feeds also hides candidates".

User-visible: only All feeds losing linked articles and its total dropping (by ~555 today). Everything else
is API for T-033; checked with `curl` in QA.

### Open points
1. **How All feeds leaves out candidates.** Options: (a) a `followed=true` filter the All feeds page passes,
   default unchanged; (b) the default list hides candidates and Suggestions/Library pass `include_candidates`;
   (c) filter by `source=feed`. **Recommend: (a).** One opt-in filter for the one view that needs it, and the
   candidate feed's page keeps working through `feed_id`. (c) is wrong after a follow: a followed candidate's
   linked articles keep `source=link` but belong in All feeds.
   *Settled 2026-12-23: (a), a `followed` filter.*
2. **Fix All feeds here or in T-033.** The ticket is API-only, but without the one-line FE change All feeds
   keeps showing linked articles until T-033 merges. **Recommend: here** (one prop and its test).
   *Settled 2026-12-23: here.*
3. **Candidates route shape.** `GET /api/feeds?status=candidate` (ticket's first idea) or a sibling
   `GET /api/feeds/candidates`. **Recommend: sibling route**: it returns a different shape (with counts) and
   keeps `GET /api/feeds` meaning "feeds I follow".
   *Settled 2026-12-23: `GET /api/feeds/candidates`.*
4. **What "saved" counts.** `triage=saved` only, or also articles marked done. **Recommend: `triage=saved`**,
   matching the ticket and the Library Queue; done-but-not-saved is rare (done is set from the article page).
   *Settled 2026-12-23: `triage=saved` only.*

No architecture exceptions needed.

*Go-ahead 2026-12-23*

## Build log
**Step 1** Red: `test_list_items_and_detail_carry_their_feed_status` failed with `KeyError: 'feed_status'`.
Green after adding `feed_status` to `DocumentSummary`.

**Step 2** Red: `test_followed_filter_splits_followed_feeds_from_candidates_on_page_and_count` (`list_page()` got
an unexpected keyword `followed`), `test_followed_filter_leaves_linked_articles_out_of_items_and_total` (both
items returned), and the All feeds test `asks only for followed feeds` (no `followed` param sent).
`test_suggestions_and_a_candidates_page_include_its_linked_articles` is a guard and passed before the change.
`followed=true` uses `is_distinct_from(candidate)` so a feedless document would still count as followed.

**Step 3** Red: `test_targets_are_article_links_in_link_order_distinct_without_self_or_removed_feeds` and
`test_sources_are_articles_linking_here_newest_first` (`DocumentLinkRepo` has no `targets`/`sources`),
`test_detail_lists_links_out_and_in_as_summaries` (`KeyError: 'links'`). The repo methods take
`exclude_feed_status` like `DocumentRepo`'s list, so the service's `HIDDEN` stays the one rule. The frontend's
detail fixture gains empty `links`/`linked_from` (required in the generated type).

**Step 4** Red: `test_candidates_with_counts_count_articles_saves_and_citing_followed_feeds` and
`test_candidates_sort_by_saves_then_citations_then_articles` (no `candidates_with_counts`),
`test_candidates_lists_candidate_feeds_with_their_counts` (405: only `DELETE /feeds/{feed_id}` matched).
Three correlated count subqueries; 0.23 s for 299 candidates on a copy of the real DB. Top today: OpenAI
Developers (12 articles, cited by 5 feeds), Epoch AI (39, 4), METR (4, 4).

**Step 5** Red: `test_get_returns_a_feed_of_any_status`, `test_get_unknown_feed_raises_not_found` (no
`FeedService.get`), `test_get_feed_returns_a_candidate_and_404s_an_unknown_id` (405). `remove` now goes through
`get`. The same API test checks `/feeds/candidates` still answers, declared before `/feeds/{feed_id}`.

**Step 6** `test_following_a_candidate_moves_it_and_its_linked_article_to_followed` is a guard: it passed first
time, since T-031 already matches the linked article by URL on refresh.

**Step 7** architecture.md "API conventions": the `followed` filter, `feed_status`, `links`/`linked_from`,
`GET /api/feeds/{id}`, `GET /api/feeds/candidates`, follow by `POST /api/feeds`. `make check` green.

## Review
`/multi-review` of PR #33 (bugs, ponytail, spec, frontend). Frontend: no findings. Spec: every Scope item done.

Fixed:
- **`links` came back in URL order, not page order** (bugs, high, verified). `page_links` returned a set and
  `extract_pending` inserted `sorted(urls)`, so `min(id)` meant alphabetical. `page_links` now returns a list in page
  order (deduped) and the loop keeps it. Red: `test_page_links_are_absolute_normalized_http_links_in_page_order_...`
  (got a set) and `test_links_are_recorded_in_page_order` (a.example.org first). Rows from T-031's pass stay in URL
  order: `shortcut:` comment in `services/links.py`, noted in architecture.md.
- **Candidates query counted twice** (bugs, ponytail). ORDER BY repeated the three correlated subqueries; it now
  orders by their labels (compiled SQL: 3 counts, was 6).
- **Guard comment on `followed`** (spec): `is_distinct_from` keeps feedless documents in on purpose.

Dropped:
- `cited_by` spells followed as `in_([ACTIVE, PAUSED])` instead of sharing `NOT_FOLLOWED` (spec, nit). A repo
  can't import the service constant, and a new status would safely not count as followed.

Carried to T-033: the API it builds on (below, and in its `## Carried over`). New ticket T-037: raw
`<iframe>` markup in 13 Hamel excerpts, seen during `/qa` (pre-existing, not from this PR).

### Lessons
- The plan promised "link order" without checking how T-031 stored rows; a test with links out of alphabetical
  order would have caught it in step 3. When a plan relies on an existing table's ordering, check the writer.
- Correlated subqueries in `order_by`: order by the labels. Worth a line in architecture.md if it recurs.

## Manual QA
Run from this worktree: its `data/app.db` is a copy of main's with T-031's link pass (1,884 visible
articles, 541 of them linked, 299 candidate feeds). API http://localhost:8007, frontend http://localhost:5180
(`make dev`, `make dev-fe`). Everything but walkthrough step 1 is API: use `curl` or http://localhost:8007/docs.

### Walkthrough
1. [x] Open All feeds (http://localhost:5180/feeds): every row is from a feed in the sidebar (the page shows no
   count; `curl -s 'localhost:8007/api/documents?followed=true' | jq .total` gives ~1,343 of ~1,884). Suggestions (http://localhost:5180/) still lists linked articles from blogs you don't
   follow.
2. [x] `curl -s localhost:8007/api/documents/1 | jq '.links | length, (.[0:3][] | {title, feed_title, feed_status})'`
   ("Best of metadata in 2026"): ~45 links, in the order the post links them, each with its blog's title and
   `candidate` (or `active` for your own feeds).
3. [x] Take one of those ids: `curl -s localhost:8007/api/documents/<id> | jq '.linked_from[] | .title'` lists
   "Best of metadata in 2026" (and any other post citing it).
4. [x] `curl -s localhost:8007/api/feeds/candidates | jq '.[0:5][] | {title, articles, saved, cited_by}'`: the
   suggested feeds, most saved first, then the most cited (OpenAI Developers, Epoch AI, METR near the top
   unless you've saved some).
5. [x] Follow one: `curl -s -X POST localhost:8007/api/feeds -H 'content-type: application/json' -d
   '{"url": "<its feed_url>"}'` → 200 `active`; it shows in the sidebar, is gone from `/api/feeds/candidates`,
   and its articles now show in All feeds.

*Walkthrough ticked 2026-12-23 (user: all good; step 2's jq filter fixed in the ticket first).*

### /qa checks
/qa run 2026-12-23 at 436bca8 (on a copy of the worktree DB: fixtures have no links or candidates):
1. [x] `GET /api/documents?followed=true` and `?followed=false`: totals add up to the unfiltered total; no
   `candidate` in the first, only `candidate` in the second (`feed_status`). (QA: totals 1,343 + 541 = 1,884 unfiltered; first 100 of `followed=true` all `active`, of `false` all `candidate`)
2. [x] `GET /api/documents?feed_id=<a candidate>` lists its linked articles; `?feed_id=<removed feed>` is empty. (QA: candidate 12 (Andy Pavlo) → total 2, both `candidate`, matching `sqlite3`; the copy had no removed feed, so feed 2 was set `removed` in the QA DB only → total 0 of its 23)
3. [x] Detail of an article with no links: `links` and `linked_from` are `[]`. Detail of a linked article whose
   only citing article belongs to a removed feed: `linked_from` is `[]`. (QA: document 326 → `links: []`, `linked_from: []`; document 27, cited only from feed 2: `linked_from` `[2]` before, `[]` with feed 2 removed)
4. [x] `GET /api/feeds/<candidate id>` → 200 with `status: candidate`; `GET /api/feeds/999999` → 404
   `{"detail": "Feed not found"}`; `GET /api/feeds/abc` → 422; `GET /api/feeds/candidates` → 200 list (not caught
   by the id route). (QA: `/feeds/12` 200 `status: candidate`; `/feeds/999999` 404 `{"detail":"Feed not found"}`; `/feeds/abc` 422; `/feeds/candidates` 200 array of 299)
5. [x] `GET /api/feeds/candidates` on the real DB answers in well under a second; counts match a hand `sqlite3`
   count for one feed; order is saved, then cited_by, then articles descending. (QA: 0.024 s; top OpenAI Developers 12/0/5, Epoch AI 39/0/4, METR 4/0/4; `sqlite3` for OpenAI Developers 12/0/5; 0 order inversions over (saved, cited_by, articles))
6. [x] `GET /api/documents?followed=maybe` → 422. (QA: 422)
7. [x] UI: All feeds, a feed page, Suggestions and an article page render with no console errors; All feeds'
   paging still works (page 2 shows different rows). (QA: all four pages rendered, console clean; All feeds page 2 shows different rows; screenshots /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-7/screens/7a-7e. Seen, not from this PR: a Hamel summary starts with a raw `<iframe ...googletagmanager...>` string on Suggestions)

Explainer: ~/explainers/2026-12-23-T-032-link-api.html at 9932df8
