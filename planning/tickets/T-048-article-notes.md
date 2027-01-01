---
id: T-048
title: "Notes: create and open an article's Obsidian note"
milestone: M11
status: todo
blocked_by: [T-047]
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

### Open points (draft, with leans)
1. **Finding the note again.** (a) Store the note's path on the article. (b) Store nothing: put the article's ID
   in the note's front matter and search the folder for it. **Lean (b)** if T-047 shows nothing against it: it
   survives renames and moves within the folder, and needs no migration.
2. **File name.** *Settled 2027-01-01:* the cleaned, shortened title, then the article's ID:
   `How to build an agent (1234).md`. Easy to browse, and always unique. Without a title: `Untitled (1234).md`.
3. **Starting text.** **Lean:** properties only, no headings, so the note starts blank.
4. **Showing which articles have notes** (in Library, say). **Lean:** not in this ticket.

## Out of scope
- Editing or showing notes in the app. AI features that read notes. An in-app setting for the folder.
- Feedback on recommendations (M8).
