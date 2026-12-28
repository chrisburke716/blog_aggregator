---
id: T-039
title: "Relative links and images in article bodies point at the app"
milestone: —
status: in-progress
blocked_by: []
---

## Problem
Found 2026-12-27 on `/articles/1885` (lucumr). The feed's HTML uses root-relative hrefs
(`/2026/12/13/a-language-for-nobody/`). `content_html` is stored as the feed sends it (`ingestion/content.py`
only runs `nh3.clean`) and rendered on `localhost:5173`, so the browser resolves those links against the app:
`http://localhost:5173/2026/12/13/a-language-for-nobody/`, which doesn't exist. Relative `<img src>` breaks the
same way. On 2026-12-27, 51 local articles had a relative `href` or `src` (25 with `src`).

Link extraction is not affected: `ingestion/links.py` already resolves hrefs against the article URL (T-031).

## Goal
Every link and image in an article body points at the original site. Links stay external: an article in the
DB is reached through the page's Links / Linked from lists, not by rewriting body links (settled 2026-12-27).

## Scope (to settle at /plan-ticket)
- Resolve relative `href` and `src` against the document's `url` when rendering (`ArticleContent.tsx`, after
  DOMPurify, with `new URL(value, documentUrl)`). In-page `#` links (footnotes) stay as they are.
- Tests: a root-relative link, a path-relative link and a relative image render absolute; a `#` link doesn't.

### Open points (draft, with leans)
1. **Where to resolve.** (a) Frontend at render time; (b) backend at ingestion (`from_html`, nh3
   `attribute_filter` with `urljoin`), plus a backfill of stored `content_html`. **Lean (a)**: it fixes every
   stored article with no data migration and keeps one place that prepares article HTML for display.
2. **`srcset`** on images (a list of URLs). Resolve it too, or leave it. **Lean: resolve it** if any stored
   article has a relative one; check at planning.

## Out of scope
- Rewriting body links to in-app `/articles/N` pages.

## Plan
Checked 2026-12-28 against the local DB: 43 articles have a relative `href`, 29 a relative `src` (root-relative
`/assets/...`, and Hamel's path-relative `images/x.png`, `../../../blog/posts/...`), none a relative `srcset`
or `poster`. Resolving Hamel's samples against the document `url` with standard URL rules lands on the right pages.

1. **Resolve relative URLs at render time.** `features/articles/articleHtml.ts`: a `resolveUrls(root, baseUrl)`
   next to `tidySpacing`, rewriting every `href` and `src` to `new URL(value, baseUrl).href`. In-page `#` links
   are left alone (the `target="_blank"` hook depends on that prefix), and a value `new URL` can't parse is kept
   as written. `ArticleContent` takes the document `url` and runs it after DOMPurify; `routes/article.tsx` passes
   `doc.url`. Tests (`articleHtml.test.ts`):
   - a root-relative link (`/2026/12/13/post/`) becomes `https://site/2026/12/13/post/`
   - a path-relative link (`../other/`) and a relative image (`images/a.png`) resolve against the article's path
   - a `#fn1` link stays `#fn1`; absolute, protocol-relative and `mailto:` links are unchanged
   - `<source src>` / `<video src>` resolve too (any element with `src`)
2. **Verify** in the running app: `/articles/1885` (lucumr) links go to lucumr.pocoo.org; a Hamel article with
   `images/...` shows its images.

User-visible: links and images in article bodies work. No backend, API or data change; stored `content_html`
stays as the feed sent it.

Decided here (one clear answer, not open points):
- **Where:** frontend at render time (lean (a)). It fixes every stored article with no backfill and keeps one
  place that prepares article HTML for display; link extraction already resolves on its own side.
- **`srcset`:** not resolved. No stored article has a relative one; add it here if one turns up.

### Open points
None. No architecture exceptions needed; this takes both draft leans.

*Go-ahead 2026-12-28*

## Build log
**Step 1** (2026-12-28). Red: the `resolveUrls` tests failed with `resolveUrls is not a function`. Built as
planned with `URL.parse` (returns `null` instead of throwing). Deviation: a protocol-relative URL
(`//cdn/a.png`) now takes the article's scheme (`https:`) instead of staying as written, which would load it
over the app's `http:`; the test asserts that. `make check` green.

**Step 2** (2026-12-28). Verified in the running app (headless Chromium, worktree ports): `/articles/1885`
(lucumr) has no relative links left, and its post links point at `https://lucumr.pocoo.org/...`;
`/articles/26` (Hamel) resolves `images/...` to `https://hamel.dev/blog/posts/benchmarks/images/...`, and all
11 images load after scrolling.

## Review
`/multi-review` 2026-12-28 (bugs, ponytail, spec, frontend). No blockers. All four confirmed the plan's scope,
the DOMPurify-then-resolve order, and that the `#` exception keeps footnotes in the tab.

Fixed:
- `resolveUrls` had been inserted between `tidySpacing` and its "Blogger pads posts" comment (all four). Moved it.
- An empty `href=""` / `src=""` resolved to the article's own URL (bugs, frontend). Empty values now stay empty.
  Tests added for both, and for an unparsable value (`http://[bad`) staying as written, which the plan promised
  but no test covered.

Dropped:
- Absolute URLs get re-serialized by `URL` (host lowercased, characters encoded): equivalent URLs, harmless.
- `URL.parse` needs Chrome/Firefox 126+ or Safari 18+: a single-user local app on a current browser.
- Relative `srcset` / `poster`: decided at planning, none stored.
- A stored `doc.url` that differs from the page's real location (redirect, tracking host) would misresolve
  path-relative links: low confidence; the Hamel and lucumr URLs checked resolve correctly.

### Lessons
- Inserting a function above another one: check that the comment above the insertion point belongs to the old
  function. Four reviewers caught what a glance at the diff should have.
- Edge values (empty, unparsable) belong in the first test table. The plan named the unparsable case but the
  first test pass skipped it.

## Manual QA
### Walkthrough
1. [x] With `make dev` + `make dev-fe` running, open `/articles/1885` (lucumr, "Endings and beginnings"). Expected:
   the body text and its links show as before.
2. [x] Hover or click a link to another lucumr post in the body (e.g. "a language for nobody"). Expected: it opens
   `https://lucumr.pocoo.org/2026/12/13/a-language-for-nobody/` in a new tab, not a `localhost` page.
3. [x] Open `/articles/26` (Hamel, benchmarks). Expected: the images in the body show (before this change they
   were broken), and scrolling down loads the rest.
4. [ ] Click a footnote link (e.g. in `/articles/1386`). Expected: it stays in the same tab with `#fn1` in the
   URL. The page doesn't scroll yet: ingestion strips the target ids, fixed in T-042.

### /qa checks
The fixture feeds have no relative links, so `/qa` adds one document to the QA DB (after `make seed-fixtures`)
with `url` `https://site.example/blog/posts/this-post/` and a body containing: a root-relative link
(`/2026/12/13/post/`), a path-relative link (`../../other/`), a relative image (`images/a.png`), a
protocol-relative image (`//cdn.example/b.png`), a `#fn1` footnote link with its target, an empty `href=""`
link, and an absolute link.

/qa run 2026-12-28 at c6c30c5:
1. [x] The root- and path-relative links render as `https://site.example/2026/12/13/post/` and
   `https://site.example/blog/other/`, each with `target="_blank"` and `rel="noopener noreferrer"`. (QA: both hrefs exactly as expected, both `_blank` + `noopener noreferrer`)
2. [x] Both images render with absolute `src` (`https://site.example/blog/posts/this-post/images/a.png`,
   `https://cdn.example/b.png`) and `loading="lazy"`; the page's own requests go to `site.example`/`cdn.example`,
   never to `localhost/.../images/a.png`. (QA: `src`s as expected, both `lazy`; the only `.png` requests were to site.example and cdn.example)
3. [x] The `#fn1` link keeps `href="#fn1"` with no `target`; clicking it stays on `/articles/<id>` and scrolls to
   the footnote. (QA: `href="#fn1"`, no `target`/`rel`; click left URL at `/articles/12#fn1`, one tab, scrollY 3229. The QA document had its target `id` hand-written; real articles lose theirs at ingestion, so the jump itself waits on T-042)
4. [x] The empty `href=""` link stays empty, and the absolute link is unchanged. (QA: `href=""`; absolute stays `https://other.example/a`)
5. [x] A fixture article (murat) still renders its body as before: text, links, no layout change. (QA: `/articles/11` 25 paragraphs, absolute links unchanged; screenshot matches the usual layout)
6. [x] No console errors or warnings on either article page (broken-image 404s on the made-up hosts excepted). (QA: only two `ERR_NAME_NOT_RESOLVED` for the made-up image hosts, plus the React DevTools hint)

Explainer: ~/explainers/2026-12-28-T-039-relative-links.html at 8d75bba

## Carried over
- Footnote targets: `nh3.clean` drops `id`, so in-page `#` links don't jump. Filed as T-042.
