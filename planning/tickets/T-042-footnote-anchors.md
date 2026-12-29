---
id: T-042
title: "Footnote links in article bodies don't jump: ingestion strips ids"
milestone: —
status: done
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

## Scope
- Let nh3 keep `id` (and `name` on `<a>`) in `from_html`.
- Re-clean stored articles from `content_raw_html` so the existing ones get their targets back.
- A test that a footnote's `id` survives ingestion.
### Draft points (settled in the plan below)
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
5. **Back returns to the reading position.** In the browser (worktree stack), open a footnoted article, scroll
   to a marker, click it, press Back: the marker is back in view, not the top of the page. If it lands at the
   top, set `scrollRestoration: true` in `frontend/src/router.ts` and re-check; also check that opening an
   article from a list still starts at the top. jsdom can't scroll, so this is a Manual QA check, not a unit test.

### Open points
1. **Backfill as an Alembic data migration that imports `clean_html` from app code.** (a) migration imports
   `clean_html`; (b) migration copies the nh3 call inline; (c) a one-off make target instead.
   **Recommend: (a).** It runs once on every checkout's DB with `make migrate` (precedent: T-017 refetch,
   year-1 dates). Importing app code means a later change to the cleaner changes what this migration would do,
   but only on DBs that skipped it, and "clean with today's rules" is the right result there anyway. (b)
   duplicates the allow-list; (c) needs remembering in every worktree.
   *Settled 2026-12-28: (a), a data migration importing `clean_html`.*

2. **Back after a footnote jump** (raised in review, early stop 2026-12-28). Each click on `#fn:1` or its `↩`
   back-link adds a history entry (normal browser behavior, and TanStack Router picks it up). The article page's
   Back link calls `history.back()`, so after a jump and a return it takes three Backs to leave the article,
   and a Back to the hash-less URL may also scroll to the top. Options: (a) keep browser behavior: Back steps
   through the jumps, as on Wikipedia; (b) handle `#` link clicks in `ArticleContent`: `preventDefault`, then
   `scrollIntoView` on the target, with no history entry and no `#fn:1` in the URL; (c) (a), plus make the
   page's Back link skip hash entries (needs our own history counting).
   **Recommend: (b).** Footnotes read like a scroll within one page, and one Back leaving the article is what
   the page's Back link promises. Cost: you can't copy a link to a footnote, and the browser's own Back no
   longer returns from a footnote to its marker (the `↩` link does).
   *Settled 2026-12-28: (a), browser behavior. Back from a footnote must return to where the reader was
   (the marker's scroll position), not the top of the article. The 3-Back case only arises when returning via
   `↩` (a new jump), which is accepted. Step 5 checks Back's scroll position and turns on the router's scroll
   restoration if it lands at the top.*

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
- **Review fixes** Red then green for both: `clean_html` passed only `id` under `"*"`, which replaces nh3's
  generic attributes, so `title` and `lang` were stripped everywhere (test now asserts both survive; the
  worktree DB was re-migrated). `tidySpacing` removed `<p id="fn1"><br></p>`, a target that ingestion now
  keeps (it now skips blocks with an id).
- **Step 5** Headless Chromium on the QA stack with a copy of the worktree DB: scroll a marker into view,
  click it, browser Back. `/articles/1386`: 1167 → 3210 (`#fn1`) → 1167; `1610`: 189 → 11332 → 189; `1605`:
  235 → 3612 → 235, marker in view each time. The browser restores the position itself (the router doesn't
  reset scroll on a popstate), so `scrollRestoration` stays off and no code changed.

## Review
`/multi-review` on PR #39 (bugs, ponytail, spec, frontend).
- Fixed: `title`/`lang` dropped by the `"*"` override (ponytail, verified in Python: 76 raw bodies on main
  have `title=`). `tidySpacing` deleting id-bearing `<br>` spacers (bugs). A guard comment in
  `ArticleContent.test.tsx` on why `SANITIZE_NAMED_PROPS` stays off (spec).
- Early stop: Back after a footnote jump (frontend, suggested intercepting `#` clicks). Settled as open point 2
  (a): keep browser history; step 5 confirmed Back returns to the reading position. Its /qa check is in
  Manual QA.
- Dropped: app-id collisions from future feeds (bugs, low): no stored id collides, the React root is
  found only at startup, and a clash would mislabel at most one MUI aria reference. Migration loads all rows at
  once (bugs, nit): about 1.9k rows. Migration imports app code (bugs): settled at plan, open point 1.

## Lessons
- Check the allow-list against the library's defaults, not only that the new attribute appears: the `"*"`
  override silently removed two attributes, and a test asserting only what was added couldn't see it.
- When a change makes something work that was dead before (footnote links), ask what new user paths it opens
  (history, Back) at plan time. That would have made open point 2 a plan question instead of an early stop.

## Follow-ups
- After merge, run `make migrate` in the main checkout so main's DB gets the re-cleaned bodies. No deferred work.

## Manual QA
### Walkthrough
1. [x] With `make dev` + `make dev-fe` running in this worktree (its DB already migrated), open `/articles/1386`
   (Colin Breck, "When Impressive Performance Gains Do Not Matter") and scroll to the first footnote marker.
   Click it. Expected: the page jumps to footnote 1 at the bottom, in the same tab, with `#fn1` in the URL.
2. [x] Press the browser's Back. Expected: you are back at the marker, where you were reading, not at the top.
3. [x] Open `/articles/1610` ("What Makes Art Great?", Substack footnotes) and click a marker, then the
   footnote's own number to return. Expected: both jumps scroll; one more Back from there steps back through
   them (accepted, open point 2).
4. [x] Open `/articles/1900` and click a "details" link in the body. Expected: it scrolls to that section
   heading (e.g. "Evolution of scope").

### /qa checks
`/qa` runs on its own stack with a copy of this worktree's migrated DB (real articles with footnotes; the
fixture feeds have none), never `data/app.db` itself.

/qa run 2026-12-28 at ab532f3:
1. [x] `GET /api/documents/1386` returns `content_html` containing `id="fn1"`, and `1605` contains `id="fn:1"`. (QA: both 200; `id="fn1"` in 1386, `id="fn:1"` in 1605)
2. [x] Clicking the first footnote marker in `/articles/1386`, `1605` and `1610` moves scroll down to the
   target, which is in the viewport; the URL keeps `/articles/<id>` plus the hash, and no new tab opens. (QA: 1386 1167→3210 `#fn1`, 1605 235→3612 `#fn:1`, 1610 189→11332 `#footnote-1`; target in view, one tab each)
3. [x] Browser Back after each jump restores the scroll position from before the click, and the marker is in
   view. (QA: back to 1167, 235, 189 exactly, marker in view each time)
4. [x] In `/articles/1605`, the footnote's `↩` back-link scrolls back to its marker. (QA: `↩` → `#fnref:1`, marker in view at 627)
5. [x] In `/articles/1900`, a `#evolution-of-scope` link scrolls to the "Evolution of scope" heading. (QA: "Evolution of scope" heading in view at 118272)
6. [x] The app's Back link after a footnote jump and a browser Back leaves the article for the page it came
   from (opened from `/feeds`). (QA: opened from `/feeds/46`; jump, browser Back, app Back → `/feeds/46`. A first run that loaded the article by URL went to `/`, expected with no in-app history)
7. [x] Opening an article from a list starts at the top, and external links in the body still have
   `target="_blank"` and `rel="noopener noreferrer"`. (QA: list scrolled, article opened at scroll 0; 6 external body links, all `_blank` + `noopener noreferrer`)
8. [x] `/articles/26` keeps `title="Click image to enlarge."` on its image links (the attribute review found
   dropped). (QA: 11 links with `title="Click image to enlarge."`)
9. [x] No console errors or warnings on these pages (broken third-party images excepted). (QA: no console errors, warnings or page errors on 1386, 1605, 1610, 1900, 26, `/feeds/46`)

Explainer: ~/explainers/2026-12-28-T-042-footnote-targets.html at 895ec89
