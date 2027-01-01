---
id: T-051
title: "Feedback: comments and a \"great\" rating"
milestone: M8
status: todo
blocked_by: [T-049]
---

## Goal
Tell the system how it did on an article, in my own words or with one click. Claude looks for patterns in this later,
outside the app (M9).

## Scope
- A freeform comment on an article: about the article, or about why it was or wasn't a good recommendation.
  Separate from notes, which live in Obsidian (M11) and are about what I learned.
- A one-click "great" rating (replaces favorites, Q-03), stored as a user rating (rater=`user`).
- Both on the article page, editable and removable, saved in the DB.

## Out of scope
- Using any of it in ranking, or analysing it in the app (M9).

## Open points (settle in /plan-ticket)
1. **One comment per article or several?** Lean: one that I can edit.
2. **Articles the app missed.** My notes mention "missed recommendations", which have no article page if the app never
   stored them. Lean: only articles in the app for now; a low-scored article that should have ranked high is covered
   by a comment and a label.
3. **Commenting when dismissing.** That is when I know why something is irrelevant, but it happens in the list.
   Lean: article page only at first.
