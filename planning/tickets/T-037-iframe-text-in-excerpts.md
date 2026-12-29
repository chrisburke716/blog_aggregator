---
id: T-037
title: "Raw <iframe> markup in Hamel excerpts"
milestone: —
status: in-progress
blocked_by: []
---

## Problem
Found in T-032's `/qa` run (2026-12-23). 13 Hamel's Blog articles (ids 26-29, 32, ...) have an `excerpt` that
starts with literal text `<iframe height="0" src="https://www.googletagmanager.com/ns.html?id=GTM-PKGWQMKL" ...>`,
shown as-is in the Suggestions and feed lists. Likely Google Tag Manager's `<noscript>` snippet in the feed's
summary HTML, which survives `nh3.clean` + `html_to_text` in `ingestion/content.py` as text.

## Scope
- Reproduce with a fixture entry carrying the GTM `<noscript><iframe>` snippet; fix the excerpt (and plain text)
  so markup like this never shows as text.
- Repair the stored excerpts (re-derive, or a one-off migration).

## Plan
Root cause (checked 2026-12-29): `nh3.clean` treats a `<noscript>` element's content as raw text, so
`<noscript><iframe …></iframe></noscript>` comes out as the escaped text `&lt;iframe …&gt;`, which
`html_to_text` turns back into literal `<iframe …>`. Hamel's description HTML carries Google Tag Manager's
`<noscript>` snippet, so the junk lands in the excerpt, `content_text` and the article body (shown as text).
In the local DB: 14 documents have `<noscript` in `content_raw_html`: 13 Hamel's Blog, 1 Amp News
(id 2210, a `<noscript><video>` fallback, also shown as literal markup). Simon Willison's
post about YouTube iframes (id 5070) has a legitimately escaped `&lt;iframe` in a `<pre>` and must stay.

Decided (one clear answer, not an open point): drop `<noscript>` *with its content* in `clean_html`
(nh3 `clean_content_tags`, alongside its default `script`/`style`). Its content is a no-JS fallback for
something we already strip (trackers, JS widgets). Feeds that put lazy-load `<img>` in `<noscript>` would lose
that image, but today it shows as literal markup anyway, and no stored article has one.

1. **Cleaner drops `<noscript>`** (`ingestion/content.py`, `tests/ingestion/test_content.py`). Tests:
   - a long description (Hamel style) with the GTM `<noscript><iframe>` snippet gives an excerpt, text and
     html with no `iframe`/`googletagmanager` in them, and the excerpt starts with the post's first words;
   - a stub summary with the snippet gives a clean excerpt;
   - escaped markup in a `<pre>` (`&lt;iframe&gt;` as code) still shows as text in `content_text`.
   Fixture: add the snippet to `tests/fixtures/feeds/hamel_description_rss.xml` if an ingestion test reads
   it; otherwise inline in the unit test.
2. **Repair stored documents** (new Alembic data migration, `tests/migrations/test_migrations.py`), same
   shape as T-042's re-clean: for documents whose `content_raw_html` contains `<noscript`, re-derive
   `content_html`, `content_text`, `word_count` and `excerpt` with `from_html(raw, status)`. Excerpts of these
   rows came from the same description HTML, so re-deriving from raw gives what ingestion now would.
   Downgrade is a no-op. Tests: a row with the snippet gets a clean excerpt/text/html; a row without
   `<noscript>` (e.g. an escaped `&lt;iframe` in code) is untouched.

User-visible: Hamel excerpts in the Suggestions and feed lists start with the post's text; the Hamel article
page no longer shows an `<iframe …>` line. Nothing else changes. No `Q-`/`D-` questions touched.

### Open points
None. No architecture exceptions needed; the data migration follows T-042's precedent (imports the
ingestion cleaner, raw HTML kept so it is re-derivable).

*Go-ahead 2026-12-29*

## Build log
**Step 1** (2026-12-29) Red: the full-post and stub tests failed with the excerpt starting
`<iframe height="0" src="https://www.googletagmanager.com/…`; the `<pre>` escaped-markup test passed before and
after (guard). Fixed with `clean_content_tags={"script", "style", "noscript"}` in `clean_html` (nh3's default
set is script/style, so both stay). Tests inline in `test_content.py`; the hamel fixture wasn't needed.

**Step 2** (2026-12-29) Red: the new migration test failed while the generated revision was empty. Migration
`f87666f492bc` re-derives excerpt, html, text and word count via `from_html` for rows whose raw HTML contains
`<noscript`. On the worktree's DB copy: 14 Hamel rows fixed, no `googletagmanager` left in any html or text;
the only remaining `<iframe` excerpt is Simon Willison's post (id 5070), where it's quoted code, as intended.

## Review
`/multi-review` (bugs, ponytail, spec; no frontend changes), 2026-12-29.

Fixed:
- All three: the migration rebuilt every `<noscript>` row's excerpt from the body, so a row whose excerpt came
  from a separate feed summary (`content:encoded` bodies, extracted pages) would lose it. Now a stored excerpt
  is kept unless it contains `<`; a migration test row covers it. Checked on a fresh copy of main's DB: no
  `googletagmanager` left anywhere, Amp News' excerpt (id 2210) unchanged.
- Spec: plan said all 14 rows are Hamel's; one is Amp News. Corrected above.

Dropped:
- Bugs (gap): stubs with a leaked excerpt aren't repaired. Stubs don't store their summary HTML, so there is
  nothing to re-derive from, and no such row exists. A re-poll doesn't fix them either (existing rows keep
  their excerpt), so this is accepted, not deferred.
- Bugs (risk): the migration imports live `from_html`, so replaying it later uses a newer cleaner. Same
  accepted trade-off as T-042's `ade97528fe2a`; a newer cleaner is what we'd want anyway.

### Lessons
- When a repair re-derives a field, check where that field normally comes from per path (here: summary vs
  body) before assuming "same source". I checked only the affected feed.
- `make check` under heavy machine load (load avg 60 from other sessions) times out random frontend tests;
  `vitest --maxWorkers=1/2` or CI is the honest signal. Worth a note in docs/testing.md if it recurs.

## Manual QA
Your `make dev` DB in this worktree is already migrated. In the main checkout the migration runs at the next
`make migrate` after merge.

### Walkthrough
1. [x] Run `make migrate`, `make dev` and `make dev-fe` in this worktree, open the printed frontend URL and go to
   Hamel's Blog in the sidebar (`/feeds/2`). Expected: every excerpt starts with the post's own words, and none
   starts with `<iframe height="0" src="https://www.googletagmanager.com/…`.
2. [x] Open the Suggestions page (`/`). Expected: no Hamel item shows `<iframe …>` text.
3. [x] Open a Hamel article, e.g. `/articles/26`. Expected: the body starts with the post (here "Background"),
   with no `<iframe …>` line above it.
(User: "lgtm", 2026-12-29.)

### /qa checks
/qa run 2026-12-29 at cf08c65:
1. [x] On a fresh copy of main's DB, migrated: `GET /api/documents?feed_id=2` returns Hamel items, and none has
   `iframe` or `googletagmanager` in its `excerpt`. (QA: 200; 67 Hamel items, 0 with `iframe`/`googletagmanager` in excerpt; id 26 starts "Background Over the past few months")
2. [x] Same DB: `GET /api/documents/26` has no `googletagmanager` in `content_html`, and its `content_html`
   starts with the post's content. (QA: 200; no `googletagmanager`; `content_html` opens with `<h2>Background</h2><p>Over the past few months…`)
3. [x] Same DB: Simon Willison's YouTube post (`/api/documents/5070`) still shows the quoted `<iframe` code as
   text (escaped `&lt;iframe` in `content_html`), so the fix didn't strip real code samples. (QA: `content_html` still has `<pre>&lt;iframe style="max-width: 100%" width="560"…`)
4. [x] UI on that DB: the Hamel feed page (`/feeds/2`) and article 26 show no `<iframe` text, and there are no
   console errors. (QA: no `<iframe` in main text on `/feeds/2` or `/articles/26`; console clean; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-1/screens/4-hamel-feed.png, 4-article-26.png)
5. [x] UI on that DB: article 5070 still shows the `<iframe style="max-width: 100%" …` code block as text. (QA: code block renders the `<iframe …>` text; /var/folders/83/tn08bvyn0x9glbps3h6q64y00000gq/T/blog-agg-qa-1/screens/5-article-5070-code.png)
6. [x] Fixture seed on an empty DB (`make seed-fixtures`): no `excerpt` in `GET /api/documents` contains `<`. (QA: 200; 11 documents, 0 excerpts containing `<`)

Explainer: ~/explainers/2026-12-29-T-037-noscript-excerpts.html at 380c8e3
