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
2. **Missed recommendations.** *Settled 2027-01-01:* only articles already in the app, in two cases. Scored too low on
   an existing topic: confirm the topic (T-050). No topic covers it yet: add a new label (T-050), which also shows
   which topics to add later. A comment is optional in both. Articles the app never stored are out of scope.
3. **Commenting when dismissing.** That is when I know why something is irrelevant, but the row leaves the list at once.
   *Settled 2027-01-01:* add a "Say why" button next to Undo in the
   message shown after a dismiss (`ActionSnackbar`, 10 s); it opens a small dialog with the comment box. Nothing
   changes for a dismiss without a comment. The dialog must outlive the message, and the row's article.

## Carried over
- From T-049: user ratings keep no history. There is one per article and dimension (a unique index enforces it),
  updated in place and deleted when cleared; "great" follows the same rule.
