---
id: T-048
title: "Notes: create and open an article's Obsidian note"
milestone: M11
status: done
blocked_by: []
---

## Problem
I'm not reading what I save, because there's no organized place to write down what I get from an article.

## Goal
A Notes button on the article page opens the article's note in Obsidian, creating it the first time.

## Scope
- Setting for the notes folder (env only, `BLOG_AGG_` prefix, in `config.py` and `.env.example`). The real path
  goes only in `backend/.env`: this repo is public.
- Backend: an endpoint that makes sure the note exists and returns what the app needs to open it. It never
  overwrites or edits an existing note.
- Frontend: the button on the article page, with a clear message when the folder isn't set or can't be written.
- A new note has: title, author, published date, original article URL, and the article's page in the app.

## Constraints
- From the dev DB on 2027-01-01 (8,395 articles): 2,101 have no author and 165 no date, so leave those out when
  missing; 13 have no title; 504 titles are used by more than one article; 2,139 titles contain a character that
  is a problem in file names or Obsidian links (`/ : # [ ?`); the longest is 256 characters. So the title alone
  can't be the file name or identify the note.
- Titles and authors come from feeds: a title must never write outside the notes folder, and values must be
  escaped in YAML.
- Worktrees share main's `backend/.env`: `/qa`, tests and worktree dev servers must not write to the real vault.
- The app link must point at the main app (:5173), not a worktree's port.
- From T-047: open the note with `location.assign` in the same tab (`target="_blank"` leaves an empty tab), with the whole
  path percent-encoded. Check that the note exists first: for a missing one only Obsidian shows an error. No wait is
  needed after writing it.

## Out of scope
- Editing or showing notes in the app. AI features that read notes. An in-app setting for the folder.
- Feedback on recommendations (M8).

## Plan
User-visible: a **Notes** button on the article page, its error messages, and the note itself. Not visible: the
setting, the endpoint, and how worktrees are kept away from the real vault. No migration, nothing stored in the DB,
and opening a note doesn't change the article's state (saved, done).

1. **Setting and worktree safety.** `config.py`: `notes_dir: Path | None = None` (`BLOG_AGG_NOTES_DIR`); `~` is
   expanded, an empty value means unset, a relative path is rejected (it would write wherever the API was started).
   `.env.example`. `tests/conftest.py`: `notes_dir=None`, so no test sees the real folder. `Makefile` `dev` in a
   worktree (port other than 8000) and `/qa`'s `stack.sh` export their own folder, which wins over `backend/.env` (open
   point 4).
   - Tests (`test_config.py`): an empty value is unset; `~` is expanded; a relative path is rejected.
   - By hand, in the Build log: with the variable in a scratch `.env`, a worktree's `make dev` and the QA stack
     resolve to their own folders.
2. **Notes folder client.** New `clients/notes.py`, `NotesFolder(path)`: `find(document_id)` lists file names only
   (never opens a note) and `create(name, text)` writes with exclusive create. Folder problems raise `NotesFolderError`.
   - Tests (`tests/clients/test_notes.py`, on `tmp_path`): finds a note after a rename that keeps the ID, and after a
     move to a subfolder; ID 234 doesn't match `(a1234).md`, and article 2026
     doesn't match `Best posts (2026).md`; notes in hidden folders (Obsidian's `.trash`) don't count;
     `create` never changes a file that already exists; a missing folder is an error and isn't created; a subfolder
     that can't be listed is an error, not "no note" (that would create a second one); a failed write leaves no
     partial note.
3. **Note service.** New `services/note.py`, `NoteService.open_note(document_id)`: get the article, find its note or
   create it, return the `obsidian://open?path=` link with the whole path percent-encoded. File name: title with
   control characters and `/ \ : # ^ [ ] | ? * " < >` replaced by spaces, spaces collapsed, leading dots dropped, cut
   to 100 UTF-8 bytes (the file name limit is 255 bytes, not characters), then ` (a<id>).md`; `Untitled` when nothing is
   left. Front matter: `title`, `author`, `published` (date), `url`, `app`, `article_id`, written with PyYAML
   (already installed through uvicorn; becomes a direct dependency) instead of hand-made escaping. `app` is always
   `http://localhost:5173/articles/<id>`, a constant.
   - Tests (`tests/services/test_note.py`): the new note's properties; no author or date leaves the property out; no
     title gives `Untitled (a<id>).md`; a second open returns the same note and keeps what I wrote in it; two articles
     with one title get two notes; titles such as `../../x`, `<antirez>`, a 256-character one and an emoji one stay
     inside the folder with a valid name; `a: "b" #c` and a title with a newline read back unchanged from the YAML; the
     link decodes back to the note's path, with no raw `/`, space or `&`.
4. **Endpoint.** `POST /api/documents/{document_id}/note` → `{"obsidian_url": "..."}`; 404 for no such article, 503
   with a readable `detail` when the folder isn't set, is missing or can't be read or written. Declared before
   `/documents/{document_id}/{action}`, which would otherwise catch it. `api/deps.py`, `routers/documents.py`,
   `schemas/document.py`, `main.py`; then `make gen-api`.
   - Tests (`tests/api/`): returns the link and the note exists; 404; 503 for not set and for missing folder; the
     existing actions still work.
5. **Button.** `api/documents.ts` `useOpenNote`; new `features/articles/NotesButton.tsx` beside Save and Done;
   `openExternalApp.ts`, a one-line wrapper around `location.assign` (jsdom can't fake it); `routes/article.tsx`. It is
   disabled while the request runs. Errors show in an `Alert` with the API's message. MSW handler in `test/handlers.ts`.
   - Tests (`routes/article.test.tsx`): a click opens the link the API returned; disabled while pending; a 503 shows
     its message and opens nothing; after an error, a second click works and clears the message.
6. **Docs.** `docs/architecture.md` (client, endpoint, note format), frontend skill (the `window.location` exception),
   CLAUDE.md "Parallel work" (a worktree's notes folder), `Q-15` resolved and the decision log.

Two technical notes: clicking twice at once can't create two notes (same file name, exclusive create); and the app
can't tell whether Obsidian is installed or opened the note, so there is no message for that.

### Open points
1. **Finding the note again.** T-047: a stored path breaks on any rename or move, and reading notes to search them
   downloads the ones iCloud has offloaded, about 1 s each. (a) Store the note's path on the article. (b) Search the
   front matter for the article's ID: survives any rename, but slow. (c) Search file names ending in `(a<id>).md`
   under the notes folder: reads nothing, survives moves within the folder and renames that keep the ID; without the
   ID, or outside the folder, the app would create a second note. **Recommend (c)**, no migration. The ID is in the
   front matter too, so (b) stays possible.
   *Settled 2027-01-02: (c).*
2. **File name.** *Settled 2027-01-01:* the cleaned, shortened title, then the article's ID:
   `How to build an agent (1234).md`. Easy to browse, and always unique. Without a title: `Untitled (1234).md`.
   Follow-on: a note of my own in that folder ending in a year, such as `Best posts (2026).md`, would be taken as
   article 2026's (articles 2020-2027 exist). (a) Accept: keep only article notes there; nothing is overwritten, the
   wrong note opens and renaming it fixes that. (b) Mark the ID, `(a1234)`, which changes the settled name.
   **Recommend (a).**
   *Settled 2027-01-02: both. The folder is reserved for article notes, and the ID is marked:
   `How to build an agent (a1234).md`, `Untitled (a1234).md`. Replaces the 2027-01-01 format.*
3. **Starting text.** (a) Properties only, so the note starts blank. (b) Also headings to fill in.
   **Recommend (a)**; headings are easy to add once a habit shows.
   *Settled 2027-01-02: (a).*
4. **Notes folder in a worktree.** A worktree has its own DB copy, so its new articles get IDs that mean other articles
   in main: a note written from there could later open for the wrong article. `make dev` in a worktree would use
   `<worktree>/data/notes`, ignoring `backend/.env`, unless `BLOG_AGG_NOTES_DIR` is given on the command line; `/qa`
   uses its temp folder. Obsidian can't open a file outside a vault, so the walkthrough needs one. (a) For the
   walkthrough only, run the worktree with the real folder on the command line and use articles that are already in
   main (same ID). (b) Open the worktree's folder as a vault in Obsidian. **Recommend (a):** it tests the real
   setup, and the notes are ones to keep.
   *Settled 2027-01-02: (a).*
5. **Showing which articles have notes** (in Library, say). (a) Not in this ticket. (b) Add it here. **Recommend (a)**;
   the button reads "Notes" whether or not the note exists.
   *Settled 2027-01-02: (a).*
6. **Rule exception.** The frontend skill says never `window.location`. T-047 showed `location.assign` is the way to
   open Obsidian without an empty tab. **Recommend** the exception, only for links to another app and only in
   `openExternalApp.ts`.
   *Settled 2027-01-02: yes.*

No architecture exceptions needed: file access is a client, used only by the service.

*Go-ahead 2027-01-02*

## Build log
**Step 1** Red: 3 failures in `test_config.py` (no `notes_dir` setting). Green after. By hand, with `BLOG_AGG_NOTES_DIR`
in a scratch `.env`: a worktree's `make dev` resolves to its own `data/notes`, and a folder given on the command line
wins over that. `make dev` and `/qa` create their folder, since the app never does.

**Step 2** Red: `clients/notes.py` didn't exist. Green after, 10 tests.

**Step 3** Red: `services/note.py` didn't exist (written with step 2's tests, one red run for both). Green after, 18
tests. An article without a title leaves `title` out of the properties, like author and date.

**Step 4** Red: 3 failures, 422 because the `{action}` route caught `/note`. Green after declaring `/note` first.

**Step 5** Red: 3 failures, no Notes button. The test then caught `openExternalApp` getting TanStack's extra callback
arguments. Deviations: no `NotesButton.tsx`, since a plain `Button` next to `ArticleActions` follows how the page
already wires Save and Done; `ArticleView` gets `key={id}`, so an error doesn't follow to the next article (extra test).

**Step 6** Docs: architecture.md "Article notes", frontend skill exception, CLAUDE.md worktree line, Q-15 resolved.
`make check`: 434 backend and 229 frontend tests pass.

## Review
`/multi-review` on 2027-01-02 (bugs, ponytail, spec, frontend): no blockers.
- **Fixed:** a failed cleanup after a failed write hid the readable 503 behind a 500 (test first); the message handling
  copied between `useDocumentAction` and `useOpenNote` is one helper; comments on why the ID has an `a` and why
  `ArticleView` has a `key`; architecture.md says to move old notes away if main's DB is rebuilt, since IDs restart.
- **Dropped:** `published` is the UTC date while the page shows the local one. Kept: feeds that send only a date arrive
  as midnight UTC, and a local date west of it would be a day early. Running `uvicorn` directly in a worktree, without
  `make dev`, still uses the real folder: outside the documented commands.

### Lessons
- The file name needed a second look only because real IDs reach into the 2020s: checking a naming rule against the real
  DB during planning paid off.
- Writing steps 2 and 3's tests together gave one red run for two steps; one step at a time would show more.
- The QA gate report must link the ticket file, since that is where the boxes are ticked; now a rule in `/orchestrate`.

## Manual QA
### Walkthrough
Uses your real notes folder, so pick articles that are also in main (any older one): the notes are ones to keep.
1. [x] In this worktree, run `make migrate`, then `make dev BLOG_AGG_NOTES_DIR="<your notes folder>"` and, in a second
   terminal, `make dev-fe`. Open the frontend URL it prints, then any article: a **Notes** button sits next to Save and
   Done.
2. [x] Click **Notes**. The browser may ask once to open Obsidian; allow it. Obsidian opens a new, blank note named
   `<title> (a<id>)`, with title, author, published, url, app and article_id as properties. No empty tab is left.
3. [x] Write a line in the note, go back to the article and click **Notes** again: the same note opens, with your line.
4. [x] Rename the note in Obsidian, keeping `(a<id>)`, and move it to a subfolder. Click **Notes**: the same note opens.
5. [x] With main's `make dev` and `make dev-fe` running, click the `app` property: the article's page opens.

### /qa checks
/qa run 2027-01-02 at ba7f8be:
1. [x] API: `POST /api/documents/{id}/note` returns 200 and an encoded `obsidian://open?path=` link; the file exists in
   the QA notes folder with the article's properties, and not anywhere else.
   (QA: 200; `A Field Guide to Evals (a1).md` in the QA folder with its properties (no author in the feed, so none shown); `data/notes` not created)
2. [x] API: a second call returns the same link, and text added to the note is still there.
   (QA: same link, `my line` still at the end)
3. [x] API: after a rename that keeps the ID and a move to a subfolder, the link points to the new place.
   (QA: link points to `notes/sub/My name (a1).md`, no second file)
4. [x] API: an unknown article gives 404; `save` and `done` still work.
   (QA: 404 `Document not found`; save, done, undone and unsave all 200)
5. [x] UI: the Notes button looks right next to Save and Done; clicking it requests the `obsidian://` link and the
   article stays on screen.
   (QA: outlined button level with Save and Done; one `currentTab` navigation to `obsidian://open`, same page, no new tab)
6. [x] UI: with the notes folder gone, clicking Notes shows a readable error under the buttons, and the folder isn't
   created. After the folder is back, the next click works and the error is gone.
   (QA: 503, "Can't read the notes folder: No such file or directory" under the buttons, folder not created; then 200 and the alert is gone)
7. [x] UI: an untitled article's note is `Untitled (a<id>).md`.
   (QA: `Untitled (a2).md` (title set to null in the QA DB))
8. [x] UI: the button is reachable with Tab and works with Enter.
   (QA: reached by Tab, MUI's focus ripple shows as on Save and Done, Enter gives 200)
9. [x] UI: no console errors or warnings on the article page, apart from the failed request in check 6.
   (QA: only check 6's 503)

Explainer: ~/explainers/2027-01-02-T-048-article-notes.html at fa8876c
