# Views and article states (Q-01, Q-03, Q-07, Q-11)

Working design note. Once the open questions below are settled, the outcome moves into `docs/architecture.md`
and the tracker, and this note can be deleted.

## Views (settled 2026-12-18)

Hybrid: one article list and one list endpoint with filter params; the nav entries are named presets (default
filters, sort and row actions), each with a filter bar. Filters live in the URL, so any view can be bookmarked.

| View | Shows | Sort | Row actions |
|---|---|---|---|
| **Suggestions** | untriaged, not done, all sources (followed feeds included) | score | save, dismiss, done, follow feed |
| **Feeds** | All feeds, or one feed (sidebar); filter "untriaged" = new to me | newest | save, dismiss, done |
| **Library** | tabs: Queue (saved, not done) · Done · Favorites (if Q-03 keeps it) | newest saved / done | done, favorite |
| Search | header box → the all-articles view with `?q=` | relevance | as Feeds |

Landing page: All feeds until scoring exists (M5), then Suggestions. Favorites and Search are filters, not pages.
A feed's page can later carry its LLM profile (Q-11).

## Three meanings of "read"

The UI avoids the word "read".

- **Triaged**: saved or dismissed. A decision; it takes the article out of Suggestions.
- **Done**: finished reading. What I actually care about; it takes the article out of the Library queue.
- **Opened**: clicked into it. Recorded automatically, never shown; a ranking signal only.

## Is it a state machine?

Partly. Triage is a small state machine (exclusive states, a few allowed moves). Done, favorite and opened are
**independent flags** that can sit on an article in any triage state, so they are not states in that machine.
Mixing them into one machine would need states like "saved-and-done-and-favorited"; keeping them as separate
regions (a statechart) keeps both diagrams small. Views are then just queries over the two:
Suggestions = `new AND NOT done`, Queue = `saved AND NOT done`.

### Article triage

```mermaid
stateDiagram-v2
    [*] --> New: ingested (feed, link, web)
    New --> Saved: save
    New --> Dismissed: dismiss
    Dismissed --> New: undo dismiss
    Saved --> New: unsave (open: or Dismissed?)
    Saved --> Dismissed: dismiss (open: allowed?)
```

### Independent flags

```mermaid
stateDiagram-v2
    state "Done flag" as D {
        [*] --> NotDone
        NotDone --> Done: mark done
        Done --> NotDone: undo
    }
    state "Favorite flag (if Q-03 keeps it)" as F {
        [*] --> NotFavorite
        NotFavorite --> Favorite: favorite
        Favorite --> NotFavorite: unfavorite
    }
```

Opened is a single timestamp set the first time an article is opened; it never goes back.

Done doesn't change the triage state. Marking an untriaged article done still removes it from Suggestions,
because the Suggestions query excludes done articles. No hidden transitions.

### Feeds

Already built (T-008/T-012) except the suggested-feed parts.

```mermaid
stateDiagram-v2
    [*] --> Active: add feed
    [*] --> Candidate: discovered from a link/web article (M7)
    Candidate --> Active: follow
    Candidate --> Declined: don't suggest again (open: new status, or reuse Removed?)
    Active --> Paused: pause
    Paused --> Active: resume
    Active --> Removed: remove
    Paused --> Removed: remove
    Removed --> Active: add again
    Declined --> Active: add again
```

"Suggested feed" is a query, not a state: a `candidate` feed with at least N saved articles (and later, a good
profile score). No new state until I decline one.

## Open questions

1. **Q-03, reframed.** Because Done is its own flag, Saved already works as a queue (`saved AND NOT done`), and
   "everything I kept" is just Saved. So the remaining question is: **do I want a "this was great" mark separate
   from saving?** If yes, is it a favorite flag, or a high user rating in the `rating` table (rater=`user`, M8)?
   Lean: fold it into user ratings, with a one-click "great" button, rather than a separate flag.
2. **Unsave**: does the article go back to New (reappears in Suggestions) or to Dismissed? Lean: New.
3. **Dismissing a saved article**: allowed directly, or unsave first? Lean: allowed.
4. **Done without saving**: does it show in Library → Done? Lean: yes. Done is "I read it", wherever it came
   from.
5. **Suggestions aging**: untriaged articles stay in Suggestions forever, sorted by score. Does old unread stuff
   need to expire? Lean: no; revisit when the list gets noisy.
6. **Declining a suggested feed**: a new `declined` feed status or reuse `removed`? What's N? Lean: decide in M7.
7. **Storage (technical)**: a `triage` enum plus timestamps (`triaged_at`, `done_at`, `opened_at`, maybe
   `favorited_at`), or timestamps only with the state derived? Lean: enum plus timestamps. The enum makes invalid
   combos (saved and dismissed at once) impossible, and the service enforces the allowed moves.
