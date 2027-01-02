---
id: T-058
title: "Design: choose the app's colors"
milestone: M13
status: in-progress
blocked_by: []
---

## Goal
Replace the placeholder colors with a palette I chose, and learn enough vocabulary to say what I want.

## Scope
- A playground page (throwaway, outside the repo, like T-045's) showing real app screens: the article list, an article,
  and the graph. Changing a color updates all of them at once.
- It names each color by its role in the theme (background, surface, text, primary, secondary) and explains the
  basics in place: hue, saturation, lightness, contrast.
- It warns when text contrast is below WCAG AA (4.5:1).
- It exports values to paste into `frontend/src/theme.ts`, the one place colors are set. Then check every page.

## Out of scope
- Dark mode, fonts, spacing and layout.

## Plan
Resolves no `Q-`/`D-` question. User-visible: the app's colors (every page), nothing else. The playground isn't shipped.

**What the code does today.** `theme.ts` sets four colors: primary, secondary, page background, paper. The article list and
the article page sit straight on the page background; paper is only the graph's canvas, dialogs and menus. Primary is
the top bar, links, outlined and contained buttons, and followed feeds on the graph. Secondary is used in one place:
suggested feeds on the graph. Text colors are MUI's defaults (black at 87% and 60%).
Contrast now: links on background 5.4:1, white on the top bar 5.9:1; both pass AA.

1. **Playground** (outside the repo: source and data in `~/explainers/color-playground/`, built to one file,
   `~/explainers/YYYY-MM-DD-color-playground.html`).
   - The app's own components, not a copy: a small Vite entry imports `routeTree` and `theme.ts` from this worktree and mounts
     the app three times with in-memory routers, at `/feeds`, one article and `/graph`, all under one `ThemeProvider`.
     Changing a color re-renders all three.
   - Data: JSON saved once from this worktree's copy of the DB, served by a stubbed `fetch` that refuses anything but a
     GET. Save/Dismiss/Done therefore show the app's error message and change nothing. Captured through the API without
     starting the scheduler, so no polling and no paid scoring.
   - Controls: one picker per role, each saying where that color shows up; hue, saturation and lightness sliders, with the terms
     explained beside them; palette buttons to start from (open point 1).
   - Contrast, live, with pass/fail: text and muted text on background and surface; primary (links) on both; the label on
     a primary button or bar. 4.5:1 for text. Graph dots on surface need 3:1 (AA for graphics).
   - Export: the `palette` block for `theme.ts`, ready to copy.
   - Tests: none in the repo, since nothing ships. Checked in a headless browser: all three screens render real data, a changed color reaches
     all three including the graph canvas, a bad pair shows the warning, the export matches the pickers.
2. **Choose** (user). The build stops here: the playground link goes to the user and "which palette" is added as an open point.
   Settled with the exported values, pasted into this ticket.
3. **Apply** the values. Files: `frontend/src/theme.ts` (also drop the "Placeholder look" comment) and a new
   `frontend/src/theme.test.ts`. Set `contrastThreshold: 4.5`: MUI's default of 3 would put white labels on a
   button too light for them.
   Tests (MUI's `getContrastRatio`, on the theme the app uses):
   - text, muted text and primary each reach 4.5:1 on the background and on the surface;
   - the label on a primary button or bar reaches 4.5:1;
   - primary and secondary each reach 3:1 on the surface (graph dots).
   The current colors already pass most of these, so the red run also uses a deliberately pale primary.
4. **Check every page** and update the docs. Suggestions, Feeds, a feed page, Library, an article (code, quote, table, math),
   Graph, the dialogs, and an error and a success message. Fix any place that ignores the theme. Files: `.claude/skills/frontend/SKILL.md` (the
   contrast rule), the decision log (the palette).

Later tickets: T-054 (category colors on the graph) already plans to take its colors from the theme; its "Carried over" section has the playground
and the contrast rule.

### Open points
No architecture exceptions needed.
1. **Starting points.** Options: (a) the current colors plus four contrasting palettes; (b) the current colors and the pickers
   only. The four, all passing the contrast checks:

   | Palette | Background | Surface | Text | Muted text | Primary | Secondary |
   |---|---|---|---|---|---|---|
   | Ink blue: cool, neutral | `#f5f7fa` | `#ffffff` | `#1b2430` | `#566273` | `#2b4c8c` | `#c2570c` |
   | Forest: warm, earthy | `#f6f4ec` | `#fffdf7` | `#26291f` | `#5f6353` | `#3d5a2c` | `#a86a12` |
   | Plum: soft, more colorful | `#faf6f8` | `#ffffff` | `#2a1f28` | `#6b5a66` | `#7a2e5d` | `#2f7f86` |
   | Newspaper: black on white, one red | `#ffffff` | `#f4f4f4` | `#111111` | `#555555` | `#222222` | `#c8102e` |

   **Recommend: (a).** Reacting to real alternatives is easier than starting from a picker.
   *Settled 2027-01-02: (a), plus my own palette from Realtime Colors:* text `#001f47`, background `#fafafa`, primary `#f1824b`,
   secondary `#d959ca`, accent `#ffc999`. It names no surface or muted text, so the playground fills in `#ffffff` and `#4d6280`.
   The app has no accent role, so the playground offers the accent as a top bar color (point 3). The orange primary as link
   text on the background is 2.5:1, below AA, so a second version darkens it in the same hue to `#c44b0f` (4.6:1).
2. **Muted text as a sixth color.** The scope lists five roles. Dates, source lines and hints use a separate muted text color.
   Options: (a) add a picker for it; (b) leave it at MUI's 60% black.
   **Recommend: (a).** It is on every list row, and it is the text most likely to fail contrast.
   *Settled 2027-01-02: (a).*
3. **The top bar.** It is the largest block of color, and today it is always primary. Options: (a) a switch in the playground between
   a primary bar and a plain bar (surface color, normal text), applied in `theme.ts` if you pick plain; (b) keep it primary.
   **Recommend: (a).** It changes the feel as much as any single color, and it is a color choice, not layout.
   *Settled 2027-01-02: (a),* with accent as a third choice for palettes that have one.
4. **Is AA a warning or a rule?** The scope only asks the playground to warn. Options: (a) the playground warns, and
   `theme.test.ts` fails `make check` on a palette below the limits; (b) warn only, no test.
   **Recommend: (a).** It also protects later hand edits to `theme.ts`. The cost: you can't ship a failing color you like without
   changing the test.
   *Settled 2027-01-02: (a).*
5. **Which palette?** Choose in `~/explainers/2027-01-02-color-playground.html` and paste its export here, including the top bar choice.
   The Realtime Colors palette as sent fails three checks, so point 4's test would reject it: links on background (2.5:1), links on
   surface (2.6:1), followed dots on the graph (2.6:1, needs 3:1).
   **Recommend:** if it's the favorite, its "readable links" version (`#c44b0f` primary, passes everything), with the accent top
   bar to keep the light orange.
   *Settled 2027-01-02: my own mix,* top bar primary (as now). It passes every check; the closest is suggested dots on the
   surface, 3.0:1 against a minimum of 3.

   | Background | Surface | Text | Muted text | Primary | Secondary |
   |---|---|---|---|---|---|
   | `#f7f7f8` | `#ffffff` | `#1b2430` | `#566273` | `#2d208d` | `#0aa883` |
6. **Keep the playground?** I asked for it to last, for choosing category colors (T-054). It stays outside the repo, as scoped, but no longer depends
   on this worktree: `~/explainers/color-playground/build.sh <checkout>` rebuilds it. Noted in T-054.

*Go-ahead 2027-01-02*

## Build log
Go-ahead for points 1-4 given 2027-01-02. Point 5 was the plan's own stop; answered the same day.

- **Step 1** (2027-01-02): playground built at `~/explainers/2027-01-02-color-playground.html`; source, data snapshot and build command
  in `~/explainers/color-playground/`. Checked in a headless browser with all seven palettes: three pages on real data, each palette
  reaches all three including the graph canvas, failing pairs are flagged, the export matches the pickers, a POST is refused, a
  reload keeps the choice, no network requests, no console errors.
  - Deviation: two versions of the Realtime Colors palette, as sent and with a darker primary.
  - Found a bug in the app and fixed it here, ahead of step 4, because muted text can't be judged without it: `<Typography
    color="text.secondary">` is ignored by our MUI version, so dates, source lines and hints showed at full strength. Now
    `textSecondary` in all eight files that used it. Red run: `SourceLine.test.tsx` failed for lack of `rgba(0, 0, 0, 0.6)`. Rule
    added to the `frontend` skill. `make check` green.
- **Step 2** (2027-01-02): palette chosen (open point 5). The playground got a build script that links the packages of the checkout it
  builds from; checked by building from both the main checkout and this worktree.
- **Step 3** (2027-01-02): palette and `contrastThreshold: 4.5` in `theme.ts`, with `theme.test.tsx` (nine pairs). Red run with a pale primary
  (`#f1824b`): links on background, links on surface and followed dots failed; the other six passed.
- **Step 4** (2027-01-02): every page checked on the isolated stack with a copy of the real data: Suggestions, All feeds, a followed and a suggested
  feed, Library, two articles, Graph, both dialogs, success and error messages, 404. A sweep of all visible text found none below 4.5:1; console clean.
  - Fixed: code blocks were `grey.100`, nearly the new background color, so they vanished. Now `grey.200`.

## Review
`/multi-review` on 2027-01-02 (bugs, ponytail, spec, frontend). No bugs in behavior.

Fixed (red first: the filled warning and info rows, the focused row and the legend test failed):
- The legend's "Suggested" dot sat on the page background, where the chosen green is 2.83:1 (ponytail, spec). The legend now sits on the
  surface color, like the graph; the palette is unchanged.
- Nothing tested `contrastThreshold` (bugs, frontend): added rows for filled warning and info messages, which fail without it.
- Muted text on a sidebar row that is both selected and keyboard-focused was 3.95:1 (frontend). It turns full strength there.
- Graph labels nearly vanished where they cross the dark indigo links, 1.27:1 (bugs). Labels now have a surface-colored outline.
- Code blocks had no contrast rows (bugs): added.
- From the first `/qa` pass at 4ab5def: a hovered Save, Dismiss or Done label was 4.43:1 on MUI's own gray. `action.active` is now the muted text
  color (red first).
- The plan said nothing carries over to T-054 (bugs): corrected.

Dropped:
- Faint lines to suggested feeds, and a legend line darker than they are (frontend, pre-existing): deliberate, see T-045's review.
- Green dots drawn over followed feeds' labels (seen in `/qa`, pre-existing): carried to T-054, which reworks the dots.

### Lessons
- The plan's contrast pairs listed where a color is *mainly* used. List every place it shows, including legends and MUI's tints for selected
  and focused rows.
- A playground on the real components found a real bug (muted text) that tests and reviews had missed since the first pages.

## Manual QA

### Walkthrough
Run `make dev` and `make dev-fe` in this worktree and open the URL `make dev-fe` prints.
1. [ ] Open Suggestions. Expected: indigo top bar with white links, near-white page, dates and source lines softer than the titles.
2. [ ] Click Feeds, then a feed in the sidebar. Expected: the current feed has a light indigo tint; outlined buttons are indigo.
3. [ ] Open an article with code. Expected: indigo links; code blocks are a light gray box that stands out from the page.
4. [ ] Open Graph. Expected: indigo followed feeds, green suggested feeds, a legend on a white strip, and labels readable across the lines.

### /qa checks
/qa run 2027-01-02 at 20616c4 (the first run, at 4ab5def, failed check 7 on a hovered Dismiss label; fixed):
1. [x] Every page (Suggestions, All feeds, a followed feed, a suggested feed, Library, an article, Graph, 404): no visible enabled text below 4.5:1.
   (QA: copy of the real data; 7 to 397 text elements per page, none below)
2. [x] Article content: code, quote, table and math are all readable, and code blocks differ from the page background.
   (QA: code 13.5:1 on `#eeeeee` against a `#f7f7f8` page, quote 5.8:1, table 14.6:1; 88 formulas rendered)
3. [x] Dates and source lines use the muted color; titles use the text color.
   (QA: `#566273` and `#1b2430`)
4. [x] Graph: the canvas shows the primary and secondary colors, and the legend dots are at least 3:1 on what is behind them.
   (QA: both colors on the canvas; dots 12.3:1 and 3.03:1)
5. [x] Graph: labels are outlined where they cross links.
   (QA: seen in the screenshot; later dots still cover some labels, pre-existing, carried to T-054)
6. [x] A selected sidebar row reached with the keyboard: its second line is at least 4.5:1.
   (QA: 10:1)
7. [x] Add feed and Remove feed dialogs, a success message and an error message are readable.
   (QA: none below 4.5:1, including the hovered Dismiss button)
8. [x] No console errors or warnings.
   (QA: none, apart from the forced 500 for the error message)

Explainer: ~/explainers/2027-01-02-T-058-color-design.html at 20616c4
