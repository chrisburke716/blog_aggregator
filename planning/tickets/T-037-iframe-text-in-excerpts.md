---
id: T-037
title: "Raw <iframe> markup in Hamel excerpts"
milestone: —
status: todo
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
