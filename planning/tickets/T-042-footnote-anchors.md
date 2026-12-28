---
id: T-042
title: "Footnote links in article bodies don't jump: ingestion strips ids"
milestone: —
status: in-progress
blocked_by: []
---

## Problem
Footnote links (`<a href="#fn1">`) render, but clicking one only adds `#fn1` to the URL; the page doesn't move.
`from_html` cleans with `nh3.clean(raw)` on defaults, which drops `id` (and `name`) attributes, so the targets
are gone. Found during T-039 QA (2026-12-28): 28 local articles have in-page `#` links and none of their targets
survive in `content_html`, while `content_raw_html` still has them. Examples: `/articles/1386` (Colin Breck,
`fn1`/`fnref1`), `/articles/1610` (Nabeel Qureshi, Substack `footnote-1`/`footnote-anchor-1`), `/articles/1605`
(METR, `fn:1`/`fnref:1`), `/articles/1900` (METR, heading anchors like `#evolution-of-scope`).

## Goal
Clicking a footnote or in-page heading link scrolls to its target, in the same tab (T-039 keeps `#` links
relative and out of `target="_blank"`), for new and already stored articles.

## Scope (to settle at /plan-ticket)
- Let nh3 keep `id` (and `name` on `<a>`) in `from_html`.
- Re-clean stored articles from `content_raw_html` so the existing ones get their targets back.
- A test that a footnote's `id` survives ingestion.

### Open points (draft, with leans)
1. **Id collisions with the app page.** Feed ids land in the app's DOM (`id="root"`, MUI-generated ids).
   (a) keep ids as-is; (b) prefix them (`id="a-fn1"`) and rewrite `#` hrefs to match at render time. Lean (b) if
   any stored id collides with one the app uses, else (a).
2. **Backfill shape.** (a) an Alembic data migration re-running `nh3.clean` over `content_raw_html`; (b) a
   one-off script / make target. Lean (a): it runs once on every checkout's DB with `make migrate`.
3. **Does DOMPurify keep `id`?** It does by default, but check `SANITIZE_DOM`/named-property clobbering
   (`id="location"` etc.) and set `SANITIZE_NAMED_PROPS` if needed.

## Out of scope
- Footnote popovers or other footnote UI.

## Plan
User-visible: clicking a footnote marker or an in-page heading link in an article scrolls to its target, in the
same tab, for new articles and the ones already stored. Nothing else changes (text, excerpts and word counts
don't depend on ids). Resolves no `Q-`/`D-` question.

Draft points settled by checking the data (2026-12-28, main's DB copy): re-cleaning all 1894 stored raw bodies
with `id` kept gives 2444 distinct ids in 163 articles, and none is `root`, a MUI id (`mui-*`, `:r*:`), or a
DOM-clobbering name (`location`, `cookie`, ...). So ids stay as written, no prefixing (draft point 1 → (a)).
DOMPurify keeps `id` by default; its default `SANITIZE_DOM` already drops clobbering ids, and
`SANITIZE_NAMED_PROPS` would prefix ids without rewriting the `#` hrefs, so it stays off (draft point 3: no
change, pinned by a test). The app bar is `position="static"`, so no `scroll-margin-top` is needed.

1. **Keep ids at ingestion.** `ingestion/content.py`: one `clean_html(raw)` that calls `nh3.clean` with the
   default attributes plus `id` on every tag and `name` on `<a>`; `from_html` and `process` use it.
   Tests (`tests/ingestion/test_content.py`): a footnote's `id` (`fn:1` on an `<li>`, `footnote-1` on a `<div>`)
   and its backlink's `href="#fn:1"` survive `from_html`; an old-style `<a name="x">` keeps `name`; scripts and
   `on*` attributes are still stripped (an `id` doesn't open anything else).
2. **Backfill stored articles.** Alembic data migration (no schema change): for each `document` with
   `content_raw_html`, set `content_html = clean_html(content_raw_html)`; downgrade is a no-op (ids are
   harmless). Test (`tests/migrations/test_migrations.py`, the T-017/year-1 pattern): a row inserted at the
   previous head with a footnote in `content_raw_html` and an id-less `content_html` has the id after
   `upgrade head`; a row with no raw body keeps its `content_html` as is.
3. **Frontend pins it.** `frontend/src/features/articles/ArticleContent.test.tsx` (new, RTL): rendered article
   HTML keeps `id="fn:1"` on the target, and `<a href="#fn:1">` stays relative with no `target`. Expected to
   pass on first run (DOMPurify defaults); it guards against a sanitizer config change. No component change.
4. **Verify on real data.** `make migrate` on the worktree DB; `/articles/1386`, `1610`, `1605`, `1900` have
   their targets in `content_html` (sqlite query) and clicking a marker scrolls (Manual QA).

### Open points
1. **Backfill as an Alembic data migration that imports `clean_html` from app code.** (a) migration imports
   `clean_html`; (b) migration copies the nh3 call inline; (c) a one-off make target instead.
   **Recommend: (a).** It runs once on every checkout's DB with `make migrate` (precedent: T-017 refetch,
   year-1 dates). Importing app code means a later change to the cleaner changes what this migration would do,
   but only on DBs that skipped it, and "clean with today's rules" is the right result there anyway. (b)
   duplicates the allow-list; (c) needs remembering in every worktree.
   *Settled 2026-12-28: (a), a data migration importing `clean_html`.*

No architecture exceptions needed.

*Go-ahead 2026-12-28*

## Build log
- **Step 1** Red: `test_footnote_targets_keep_their_ids_so_in_page_links_jump` failed with every `id`/`name`
  gone from the cleaned HTML. Green after `clean_html` (nh3 defaults plus `id` on `*`, `name` on `a`), used by
  `from_html` and `process`. The script/`on*` stripping case went into the same test (`onclick` on the
  footnote `<div>`); the existing sanitize test already covers `<script>`.
- **Step 2** Red: the migration test failed at the old head (`content_html` still id-less). Green with data
  migration `ade97528fe2a`, which imports `clean_html` (open point 1).
- **Step 3** `ArticleContent.test.tsx` passed on first run, as planned: DOMPurify's defaults keep `id="fn:1"`
  and the `#fn:1` link stays without `target`. It guards against a sanitizer config change.
- **Step 4** `make migrate` on the worktree DB ran `ade97528fe2a`; `/articles/1386`, `1610`, `1605` and `1900`
  now have their target ids (`fn1`, `footnote-1`, `fn:1`, `evolution-of-scope`) in `content_html`. Clicking is
  left to Manual QA. `make check` green.
