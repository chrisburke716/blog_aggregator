---
id: T-047
title: "Spike: create and open an Obsidian note from outside"
milestone: M11
status: in-progress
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

## Plan
Nothing here is user-visible: no app code, migration, setting or stored data. The output is `## Findings`, which
T-048 builds on. No tests, so no red run: each step's evidence (the command, what happened) goes in the Build log.
The throwaway script and test page stay in the session scratchpad, uncommitted; the real vault path is written
nowhere in this repo, which is public.

Who does what: Claude writes the files, fires the links and reads the results; the user reports what only they can
see (browser prompts, leftover tabs, how properties look). Claude creates only files named `T-047 spike ...`, touches
no existing note, and deletes exactly the files it created.

1. **Write and open** (checks 1, 2). Write a note from Python into the notes folder and at once run
   `open "obsidian://open?path=<encoded path>"`. Cases: Obsidian running; Obsidian quit first; a file name shaped like
   T-048's, with parentheses, an apostrophe, `&` and a non-ASCII letter. If a note doesn't open right after the
   write, retry with growing delays to find how long indexing takes.
2. **Open from a browser page** (check 3). A static page on `localhost` with three ways to open the link: a plain
   `<a href>`, `window.location.assign` after a one-second `fetch` (what T-048's button needs: create the note,
   then open it), and `target="_blank"`. For each: is there a permission prompt, does "always allow" stick, is an
   empty tab left behind?
3. **Back to the article** (check 4). The note carries `http://localhost:5173/articles/<id>` as a property and as a
   link in the body; click both. Main's dev server must be running to see the article itself.
4. **Properties** (check 6). YAML front matter with title, author, published date, original URL, app link and
   article ID, including a title with `: " #`. Check how each shows, then edit one property in Obsidian and re-read the
   file: is the article ID still there and still easy to parse after Obsidian rewrites the YAML?
5. **Rename and move** (check 5). Rename the note in Obsidian, fire the old link; move it to a subfolder, fire it
   again. Record error or new empty note, and check that no stray file appears.
6. **Finding a note by ID** (T-048 open point 1, lean b). Read only: time a scan of the front matter of every note in
   the notes folder, and count notes that iCloud has offloaded, which a scan would have to download.
7. **Write up and clean up.** Delete the spike notes and confirm the folder is as it was. Write `## Findings`, tick the
   checks, update Q-15 in the tracker, and adjust T-048's open points.

Resolves the mechanics part of Q-15; finding a note after a rename is decided in T-048. `## Manual QA` will say there
is nothing to run: the user's checks happen during steps 2-5.

### Open points
1. **Which folder.** Obsidian knows three vaults; the one in use is the iCloud one, and it already has a folder for
   blog notes. (a) Use that folder. (b) Another folder or vault. **Recommend (a):** the spike should run where
   T-048 will write.
   *Settled 2027-01-01: (a), the existing blog notes folder (empty today).*
2. **Quitting Obsidian.** The "Obsidian closed" case needs it quit once; it is running now. (a) Claude quits it
   normally (not a force quit) and the link reopens it. (b) The user quits it when asked. **Recommend (a).**
   *Settled 2027-01-01: (a), once.*
3. **Which browser.** The default is Zen (Firefox-based), and prompts differ per browser. (a) Zen only. (b) Also
   Chrome or Safari. **Recommend (a)** if that is where the app is read.
   *Settled 2027-01-01: (a), Zen only.*

No architecture exceptions needed: no app code.

*Go-ahead 2027-01-01*

## Build log
**Step 1** Three notes written from Python and opened at once with `open "obsidian://open?path=<percent-encoded path>"`
(Obsidian 1.16.2), no retries needed. Opened = the note became the active tab in the vault's `workspace.json`, which Obsidian
saves with a delay, so the times are upper bounds: running 1.5 s; file name with an apostrophe, `&`, `é` and
parentheses 1.1 s; Obsidian quit first 5.8 s, including its start. Added: a link to a file that never existed leaves
the current note active and creates no file (what Obsidian shows is for the user to report, step 5).
