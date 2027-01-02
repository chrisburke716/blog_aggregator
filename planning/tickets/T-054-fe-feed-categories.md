---
id: T-054
title: "FE: feed categories on the graph and feed page"
milestone: M12
status: todo
blocked_by: [T-053]
---

## Goal
See at a glance on the graph what kind of source each feed is.

## Scope
- Graph: node color shows the category, with a legend. Followed and suggested feeds stay easy to tell apart.
- Feed page: the category next to the feed's name.

## Constraints
- Color is already used on the graph: the primary color for followed links, and separate colors for followed and candidate nodes
  (`graphStyle.ts`). Color shouldn't be the only signal: the tooltip names the category too.
- Keep the UI minimal: no display options unless the plan shows they're needed.

## Open points (settle in /plan-ticket)
1. **Color scheme.** (a) One color for followed, one per category for suggested. (b) One color per category for all,
   with followed marked another way, such as an outline. Compare them in a throwaway playground on real data, as in
   T-045.
2. **Order against the design work** (T-058), which may change the palette. Lean: don't wait; take the colors from the
   theme so they follow it.

## Carried over
- From T-058: try the category colors in its playground, which shows the app's real pages with color pickers and contrast checks.
  `~/explainers/color-playground/` (README there; `build.sh <checkout>`). Add one role per category, and refresh its data once the API
  returns categories.
- From T-058: category dots need 3:1 against the graph's surface; extend `frontend/src/theme.test.tsx` with each new color.
- From T-058: dots drawn after a followed feed's label cover parts of it ("Eugene Ya…"), since each node draws its own label in turn. Draw all labels
  after all dots (`onRenderFramePost`).
