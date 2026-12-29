---
id: T-044
title: "Mermaid diagrams in articles show as raw source"
milestone: —
status: todo
blocked_by: []
---

## Problem
Some posts embed Mermaid diagrams, which the original site renders in the browser with mermaid.js. The reader
shows them as a code block of diagram source (`graph TD`, `A --> B`, ...) instead. Found 2026-12-29 on
`/articles/2235` (Boris Tane, 7 diagrams).

Four local articles have them, in three markups (`content_raw_html`):
- `<pre><code class="language-mermaid">` (Boris Tane: `/articles/1406`, `/articles/2235`)
- `<pre class="mermaid mermaid-js">` inside a Quarto `<figure>` (Hamel's Blog: `/articles/43`)
- `<pre class="mermaid">` (Frederick Vanbrabant: `/articles/2342`, a `gantt` chart)

Ingestion's `nh3` cleaning drops `class`, so `content_html` keeps only `<pre>` (and `<code>`) with the source
text, and nothing marks the block as Mermaid.

## Goal
A Mermaid block in an article renders as its diagram, for new and already stored articles. A diagram that fails
to parse stays readable as its source.

## Scope
- Keep a marker for Mermaid blocks through ingestion (e.g. let nh3 keep the `mermaid` / `language-mermaid`
  class on `pre`/`code`), and re-clean stored articles from `content_raw_html`, as T-042 did for ids.
- Render marked blocks in `ArticleContent` after DOMPurify, alongside KaTeX (`features/articles/articleHtml.ts`).
- Tests: each of the three markups survives ingestion with its marker; a marked block renders an SVG; a block
  that fails to parse stays as source.

### Draft points (settled in the plan)
1. **Where to render.** (a) in the browser with the `mermaid` package, loaded only on articles that have a
   diagram (it is large: lazy `import()`); (b) at ingestion, to stored SVG (needs a headless browser or the
   mermaid CLI on the backend). Lean (a): the backend stays browser-free and mermaid upgrades apply to old posts.
2. **Safety.** Mermaid output is SVG built from untrusted text. Run it with `securityLevel: 'strict'` (no click
   handlers, labels escaped) and check whether its output needs DOMPurify's SVG profile after rendering.
3. **Detection without a class.** Feeds that send a bare `<pre>` starting with `graph TD` / `flowchart` /
   `sequenceDiagram`: sniff the first word, or render only marked blocks? Lean marked only: sniffing turns
   ordinary code samples into diagrams.
4. **Theme.** Mermaid's `neutral` theme vs colors from `theme.ts`. Lean `neutral` (light mode only).
