---
id: T-020
title: "Article rendering: math and <br> runs"
milestone: M3
status: in-progress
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
