---
id: T-020
title: "Article rendering: math and <br> runs"
milestone: M3
status: done
blocked_by: []
---

## Scope
- Render LaTeX math on the article page (murat's posts use it).
- Collapse runs of `<br>` that leave big gaps in Blogger posts.

## Carried over
- From T-017 (via T-011): split out of T-017, which is ingestion only.

## Plan
What the data shows (local DB, 11 feeds):
- Math is written as `$...$` (most), `$$...$$` and `\(...\)`, inside plain text. murat (feed 1) and lilian
  (feed 9) both use it. Money also uses `$`, in murat too: "took ... $9.60 to build, and GEPA cost $12.16",
  "$750k - $1M" (eugeneyan), "$200M at a $3.1B valuation" (hamel). `$` also appears inside `<code>`/`<pre>`.
- The big gaps are mostly empty spacer paragraphs, `<p><br></p>` (412 murat docs, a few in 2, 5, 6), and
  runs of 3+ `<br>` (128 murat docs). The "Best of" post's gaps are `<p><br></p>` before each heading.

Both fixes are display-only, in the frontend: `content_html` is already stored, so no re-ingest, no schema or
API change (T-017 already classed this as display work). `ArticleContent` stays the one place that renders
article HTML; it now runs `DOMPurify.sanitize(html, { RETURN_DOM_FRAGMENT: true })`, tidies that fragment, renders
math into it, and serializes. KaTeX output is added after sanitizing, with `trust: false` (its default), so
`\href{javascript:...}` and friends can't produce links or attributes.

1. **Spacing.** New `frontend/src/features/articles/articleHtml.ts` (pure DOM functions), wired into
   `ArticleContent.tsx`. Tests (`articleHtml.test.ts`):
   - an empty spacer paragraph (`<p><br></p>`, `<div><br></div>`, `<p>&nbsp;<br></p>`) is removed
   - a paragraph with text and a trailing `<br>` is kept as is; a paragraph holding only an image is kept
   - a run of 3+ `<br>` (whitespace between allowed) becomes 2; a single or double `<br>` is kept
   - the article page still strips `<script>` and still gives links `target="_blank"` (existing hook)
2. **Math.** Add `katex` (and its CSS, see point 3). Same module; text nodes inside `pre`, `code`, `script`,
   `style`, `textarea` are skipped. Tests:
   - `$x^2$` and `\(x^2\)` render as inline math; `$$x^2$$` and `\[x^2\]` render as display math (asserted on
     the MathML KaTeX emits, which carries the TeX source, not on class names)
   - money stays text: "$9.60 to build, and GEPA cost $12.16", "$750k - $1M", "$200M at a $3.1B valuation",
     a lone "$5"
   - `$x$` inside `<code>` or `<pre>` stays text
   - invalid TeX (`$\frac{$`) stays as the original text, no red error box
   - `$\href{javascript:alert(1)}{x}$` renders no link
   - math split across tags (`$a<b>b</b>$`) is left alone (matching is per text node)
3. **Verify** with `make dev` + `make dev-fe` on real posts: murat "In Search of a Compositional Theory of
   Self-Stabilization" (inline + display math), "GaussDB-Global" (`\(...\)`), "Writing Code vs. Shipping Code"
   (`\frac`, `\text`), murat "Best of metadata in 2026" (gaps), a lilian post, and a money post (hamel "Lies,
   Damned Lies, and AI Benchmarks"). No console errors, no horizontal overflow from wide display math.

User-visible: the article page only. Not touched: list excerpts (plain text, they keep raw `$...$`), backend.

Docs: the frontend skill's "Article HTML" section gets the tidy + math step and the KaTeX CSS exception;
`docs/architecture.md` gets one line where it describes the article page.

### Open points
1. **Which `$...$` counts as math.** Money uses `$` in several feeds, murat included.
   - (a) KaTeX's `auto-render` extension with `$` enabled: least code, but renders "9.60 to build, and GEPA
     cost " as math, and the same for "$750k - $1M".
   - (b) a small matcher of our own (~30 lines) over the same delimiters, where `$...$` only counts when the
     closing `$` isn't followed by a digit (pandoc's rule), and TeX that fails to parse stays as text.
     Catches every money case above; still misses odd ones ("$5 and $ signs").
   - (c) only `\(...\)`, `$$...$$`, `\[...\]`: no false positives, but leaves almost all real math raw.
   **Recommend: (b).** It's the only option that renders murat's and lilian's math without mangling money.
   *Settled 2026-12-19: (b), own matcher with the closing-`$`-not-before-a-digit rule; bad TeX stays as text.*
2. **All feeds or murat only.** **Recommend: all feeds.** lilian uses the same syntax, and the rule in point 1
   keeps money safe; a per-feed switch would need a schema field for one blog.
   *Settled 2026-12-19: all feeds.*
3. **KaTeX's stylesheet** (`katex/dist/katex.min.css`, plus its fonts, bundled by Vite, so it works offline).
   The frontend skill allows no CSS files beyond the global reset; KaTeX math is unreadable without its CSS.
   **Recommend: allow this one library stylesheet,** imported in `ArticleContent.tsx`, and say so in the skill.
   (Lazy-loading KaTeX only for posts with math: skipped, single-user local app; ~280 KB.)
   *Settled 2026-12-19: allowed; KaTeX's CSS is the one library stylesheet, imported in `ArticleContent.tsx`.*
4. **How far to tidy spacing.** The ticket says `<br>` runs, but most gaps (the "Best of" post included) come
   from empty `<p><br></p>` spacer paragraphs.
   - (a) remove empty spacer paragraphs and cut `<br>` runs to two (one blank line kept, as authors intend)
   - (b) `<br>` runs only (to one or two), leave spacer paragraphs
   **Recommend: (a).** (b) leaves the "Best of" gaps that motivated the ticket.
   *Settled 2026-12-19: (a), remove empty spacer paragraphs and cut `<br>` runs to two.*

No architecture exceptions needed beyond point 3. No open `Q-`/`D-` questions touched; `blocked_by` is empty.

*Go-ahead 2026-12-19*

## Carried over (out of scope, not deferred work)
- List excerpts are plain text and keep raw `$...$`; nothing planned.
- "pay $5 per $n$" still renders "5 per " as math (`shortcut:` comment in `articleHtml.ts`); revisit if a real post hits it.

## Build log
**Step 1** Red: 5 of 8 `articleHtml.test.ts` tests failed against a no-op `tidySpacing` (spacers kept, a 4-`<br>`
run kept); the 3 "keeps" tests passed, as they should. Built `tidySpacing` and wired it into `ArticleContent`.
Deviation: instead of `RETURN_DOM_FRAGMENT`, the sanitized string goes into a `<template>` (DOMPurify types the
DOM returns as nullable; a template is inert and never null). The existing article-page tests (scripts stripped,
link `target`, lazy images) still pass.

**Step 2** Red: the 5 render tests failed against a no-op `renderMath`; the 10 "leaves ... as text" tests passed,
as they should with nothing rendered. Added `katex` 0.19 and built `renderMath` (one regex per text node, code and
`pre` skipped, only `katex.ParseError` is caught, so other errors still surface), run after `tidySpacing` in
`ArticleContent`, which imports KaTeX's CSS. The JS bundle goes from 650 kB to 911 kB. Vite's 500 kB chunk warning
was already showing on `main`.

**Step 3** Checked on a copy of the real DB (QA stack, :5273, polling off) with headless Chromium at 1280px: murat
13, 191 (`\(..\)`), 88 (`\frac`, `\text`), 206, 23, 110, lilian 1229 and 1227 all render their math, with no raw
`$`/`\(` left outside code. Money posts (hamel 26, murat 12) keep every `$` amount as text. "Best of metadata in
2026" has no gaps before its headings. No horizontal overflow. The first run showed 4 console warnings from KaTeX's
strict mode: lilian writes primes as `’` (`$W’_t$`). Added a test (red: `console.warn` called once) and set
`strict: false`. Rerun: no console errors or warnings.
Docs: the frontend skill (KaTeX CSS exception, the tidy + math step) and one line in `docs/architecture.md`.

## Review
`/multi-review` of PR #21 (bugs, ponytail, spec, frontend). Verdict: ready after fixes; no high-risk findings.

Fixed (tests written first; 5 failed before the fix):
- Money and math in one paragraph: "costs $5 per month, so $x$ grows" rendered "5 per month, so " as math and left
  a stray `x$`, and "set $PATH or $HOME" rendered as italics. All four reviewers suggested pandoc's no-space rule
  too. Measured on all 1,313 stored articles: that rule would drop about 26 real formulas (lilian writes
  `$ f(x) \approx x $`), and only 5 inline spans in 3 posts are false positives, every one a run of plain words with
  no TeX command. So an inline match with two words in a row and no `\` is treated as prose (0 real formulas lost),
  and a rejected match retries from its closing `$`, which may open the real formula.
  _[bugs, ponytail, spec, frontend]_
- `tidySpacing` removed every empty `p`/`div`, including footnote anchors like `<p id="ref1"></p>`. It now removes
  only blocks holding a `<br>`. _[bugs]_
- A KaTeX error other than `ParseError` was re-thrown during render and would blank the article page. Every error
  now leaves the text as written. _[bugs]_
- Wide display math could widen the page: `.katex-display` scrolls on its own (`overflowX: auto`). _[frontend]_
- An article-page test now covers the wiring (spacer gone, math rendered), not only the `articleHtml` units. _[spec]_

Dropped:
- `useMemo` around `render(html)`: the frontend skill says no memo without a measured slow render. _[bugs, frontend]_
- `<div><p><br></p></div>` leaves an empty div: no gap without padding, and the `<br>` rule now keeps it anyway.
  _[ponytail]_
- `shortcut:` comment for money followed by math: mostly fixed by the prose rule. The rest ("pay $5 per $n$") is
  marked with a `shortcut:` comment. _[spec]_
- "5$ prices" (a closing-side `$` amount): no case in the stored data. _[ponytail]_

### Lessons
- Check reviewers' suggested rules against the stored data before adopting them. The textbook fix (pandoc's full
  rule) would have hidden real math; a 20-line script over `data/app.db` settled it in a minute.
- The plan's data survey looked at what math looks like, not at what false matches look like. Running the
  matcher over every stored article during planning would have found the prose spans before review did.

## Manual QA
Run against your real DB (`make dev` + `make dev-fe`); article ids are from the local `data/app.db`.

### Walkthrough
- [x] Open murat's "In Search of a Compositional Theory of Self-Stabilization" (`/articles/13`). Inline math
  ($\lambda(L)$, $S = 3$) is typeset in the sentence, and the two formulas under "one per badness level $p$" sit
  centred on their own lines.
- [x] Open "Best of metadata in 2026" (`/articles/1`). Each heading follows the previous list of links with a
  normal gap, not a tall blank space.
- [x] Open hamel's "Lies, Damned Lies, and AI Benchmarks" (`/articles/26`). Every dollar amount ("$200M at a
  $3.1B valuation") reads as plain text, in the body font.
- [x] Open a lilian post, "An Overview of Deep Learning for Curious People" (`/articles/1230`). `$ f(x) \approx x $`
  renders as math even with the spaces inside the `$`.

### /qa checks
/qa run 2026-12-19 at ed959ba: 10 pass, 0 fail, 0 needs you (copy of the real DB, headless Chromium; screenshots in `$TMPDIR/blog-agg-qa/screens/`).
1. [x] `\(...\)` math renders: GaussDB-Global (`/articles/191`) has KaTeX math and no raw `\(` outside code. (QA: 8 KaTeX formulas, no raw `\(` outside code)
2. [x] `\frac` and `\text` render: "Writing Code vs. Shipping Code" (`/articles/88`) has no raw `$` left outside
   code. (QA: 34 formulas, no raw `$` outside code)
3. [x] Money posts stay text: `/articles/12` ("$9.60 to build, and GEPA cost $12.16"), `/articles/422` ("$40,000
   bonus ... $61,000"), `/articles/725` and `/articles/1048` have no math where the prose has dollar amounts. (QA: 0 formulas on all four; amounts like "$1.6 million", "6.75M$", "$1,000 monthly" read as text)
4. [x] Code is untouched: a post with `$` inside `<pre>`/`<code>` shows it raw, in monospace. (QA: hamel 26 `<code>"$sourceDir"</code>` stays raw, monospace, no KaTeX)
5. [x] lilian primes: "Predict Stock Prices Using RNN: Part 1" (`/articles/1229`) renders `W’_t` as math, and the
   console has no KaTeX warnings. (QA: `W’_t` rendered, no console output)
6. [x] No horizontal page scroll at 1280px on the math posts (13, 88, 191, 1229); a display formula wider than
   the column scrolls inside its own box (check at 800px wide). (QA: no page overflow at 1280 or 800 on 13, 88, 191, 1229, 1230; no real formula is that wide, so an injected 30-term `$$..$$` at 800px scrolled inside its box (`overflow-x: auto`) with the page unchanged; 6-wide.png)
7. [x] Spacing: `/articles/1` has no empty `<p><br></p>` in the DOM, and no run of more than 2 `<br>` anywhere in
   murat posts 91, 113, 115. (QA: 0 spacer paragraphs on 1, no 3+ `<br>` run on 91, 113, 115; 7-best.png)
8. [x] Footnote-style `#` links still work in a post that has them, and links still open in a new tab. (QA: post 939 `#test_time_compute` has no `target` and jumps in page; external links `_blank`)
9. [x] Console: no errors or warnings on any page above. (QA: no errors or warnings across the run)
10. [x] Article with no `content_html` (stub) still shows the excerpt and "Read the full article" link. (QA: stub 80 and failed 31 show the excerpt and "Read the full article on the site")

Explainer: ~/explainers/2026-12-19-T-020-article-rendering.html at cb5cd99
