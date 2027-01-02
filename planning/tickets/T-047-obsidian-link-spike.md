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
1. [x] A `.md` file written into the folder from outside opens with `obsidian://open?path=<encoded absolute path>`,
   both with Obsidian closed and already running. The path has spaces and `~` in it (iCloud vault).
2. [x] It opens right after the file is written, before Obsidian has indexed it. If not, how long does it take?
3. [x] The same link works from a browser page: does the browser ask for permission each time, and does it leave an
   empty tab behind?
4. [x] The app link in the note opens the article page from Obsidian, both from a property and from the note body.
5. [x] Rename the note, then move it to another folder: what does the old link do (error, or a new empty note)?
6. [x] Author, date and URLs show as usable properties when written as YAML front matter.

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

**Step 2** Test page on `localhost:8747`, clicked by the user in Zen. Prompt on the first link; "always allow" carried
over to the others. All four opened the note: plain link, `location.assign` 1 s and 6 s after the click, and
`target="_blank"`. Only `target="_blank"` left an empty tab.

**Step 3** User: the `app` property and the body link both opened the article page on :5173.

**Step 4** User: all six properties showed properly. After the user edited `author`, Obsidian had rewritten the YAML: the title
went from double to single quotes, `article_id: 1` was unchanged.

**Step 5** User: after the rename, and again after the move to another folder, the old link gave a "not found" error.
No stray file appeared either time.

**Step 6** The notes folder was empty, so the scan ran on the 3 spike notes: 1.5 ms. Listing the vault's 260 notes without
reading them: 9 ms. iCloud had offloaded 236 of its 257 existing notes. Added: offloading one spike note (`brctl evict`)
and reading it took 1.0 s, as the read downloads it. One sample, on a good connection.

**Step 7** Deleted the three spike notes by exact path, the moved one included. No `T-047` file is left, the notes folder is empty and
the vault is back to 257 notes. Findings below; Q-15 and T-048 updated.

## Findings
Creating a note from outside and opening it works on the real vault, and nothing blocks T-048.

| Check | Result |
|---|---|
| Open a note written from outside | Works with Obsidian running (under 1.5 s) or closed (under 6 s with its start). Percent-encode the whole path, `/` included |
| Before Obsidian has indexed it | Works at once; no delay or retry needed |
| From the browser (Zen) | One permission prompt, then "always allow" holds for that page's origin. Not tested across origins: expect one more prompt for the app itself |
| Create first, then open | Works up to at least 6 s after the click |
| Empty tab | Only with `target="_blank"` |
| Note → article | Works from a property and from the body |
| Renamed or moved note | The old link shows a "not found" error and creates nothing |
| Properties | Usable, as text, date, number and links. Obsidian rewrites the YAML quoting when one is edited |

For T-048:
- Open the note in the same tab (`location.assign`), never `target="_blank"` or `window.open`.
- The backend must check that the note exists before the app opens it: the app can't see Obsidian's error.
- A stored path goes stale on any rename or move. Searching front matter survives both, but each offloaded note costs
  about 1 s to download, and most of this vault is offloaded. File names can be listed without downloading, and T-048's
  already end in the article's ID.

## Review
Skipped: every changed file is under `planning/` (CLAUDE.md, planning-only work).

**Lessons**
- Counting offloaded files while planning paid off: it changed T-048's lean, and none of the original six checks covered it.

## Manual QA
Nothing to run: no app code. The user's checks happened in steps 2-5.
