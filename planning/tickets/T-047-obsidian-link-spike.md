---
id: T-047
title: "Spike: create and open an Obsidian note from outside"
milestone: M11
status: todo
blocked_by: []
---

## Goal
Prove on the real vault that the app can create a note, open it in Obsidian, and get back to the article. Settles
the mechanics in Q-15 before T-048 builds on them.

## Scope
A few throwaway notes in the notes folder, made by hand or a script, and deleted afterwards. No app code.

## Checks
1. [ ] A `.md` file written into the folder from outside opens with `obsidian://open?path=<encoded absolute path>`,
   both with Obsidian closed and already running. The path has spaces and `~` in it (iCloud vault).
2. [ ] It opens right after the file is written, before Obsidian has indexed it. If not, how long does it take?
3. [ ] The same link works from a browser page: does the browser ask for permission each time, and does it leave an
   empty tab behind?
4. [ ] The app link in the note opens the article page from Obsidian, both from a property and from the note body.
5. [ ] Rename the note, then move it to another folder: what does the old link do (error, or a new empty note)?
6. [ ] Author, date and URLs show as usable properties when written as YAML front matter.

## Output
`## Findings` here, Q-15 updated in the tracker, and T-048's open points adjusted.
