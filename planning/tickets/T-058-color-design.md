---
id: T-058
title: "Design: choose the app's colors"
milestone: M13
status: todo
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

## Open points (settle in /plan-ticket)
1. **Starting points.** Lean: the current colors plus three or four contrasting palettes to react to, which is easier
   than starting from a blank color picker.
