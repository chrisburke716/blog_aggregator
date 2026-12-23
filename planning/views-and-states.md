# Views and article states (Q-01, Q-03, Q-07, Q-11)

Design note, settled 2026-12-18. Library (M6) and suggestions (M5) work builds from this. Open: declining
suggested feeds (deferred in M7).

## Views

Hybrid: one article list and one list endpoint with filter params; the nav entries are named presets (default
filters, sort and row actions), each with a filter bar. Filters live in the URL, so any view can be bookmarked.

| View | Shows | Sort | Row actions |
|---|---|---|---|
| **Suggestions** | untriaged, not done, all sources (followed feeds included) | score | save, dismiss, done, follow feed |
| **Feeds** | All feeds, or one feed (sidebar). Everything; an "untriaged only" toggle is optional, off by default | newest | save, dismiss, done |
| **Library** | tabs: Queue (saved, not done) · Done (done, saved or not) | newest saved / done | Queue: save, done · Done: done (undo snackbar on both); rate in M8 |
| Search | header box → the all-articles view with `?q=` | relevance | as Feeds |

Landing page: All feeds until scoring exists (M5), then Suggestions. Search is a filter, not a page. A feed's page
can later carry its LLM profile (Q-11).

## Three meanings of "read"

The UI avoids the word "read".

- **Triaged**: saved or dismissed. A decision; it takes the article out of Suggestions.
- **Done**: finished reading. What I actually care about; it takes the article out of the Library queue.
- **Opened**: clicked into it. Recorded automatically, never shown; a ranking signal only.

No favorite flag: "this was great" is a user rating in the `rating` table (rater=`user`, M8); details later.

## States

Triage is a small state machine (exclusive states, a few allowed moves). Done and opened are **independent
flags** that can sit on an article in any triage state, so they are not states in that machine; folding them in
would multiply states ("saved-and-done"). Views are queries over both: Suggestions = `new AND NOT done`,
Queue = `saved AND NOT done`, Done = `done`.

### Article triage

```mermaid
stateDiagram-v2
    [*] --> New: ingested (feed, link, web)
    New --> Saved: save
    New --> Dismissed: dismiss
    Saved --> New: unsave
    Saved --> Dismissed: dismiss
    Dismissed --> New: undo dismiss
```

### Done flag

```mermaid
stateDiagram-v2
    [*] --> NotDone
    NotDone --> Done: mark done
    Done --> NotDone: undo
```

Opened is a single timestamp set the first time an article is opened; it never goes back.

Done doesn't change the triage state. Marking an untriaged article done still removes it from Suggestions,
because the Suggestions query excludes done articles. No hidden transitions. Untriaged articles never expire
from Suggestions; old ones sink by score (revisit if it gets noisy).

**Storage:** columns on `document` (T-027): a `triage` enum (`new` | `saved` | `dismissed`) plus `triaged_at`, `done_at`, `opened_at`. The enum
makes invalid combos impossible; the service enforces the allowed moves.

### Feeds

Built in T-008/T-012 except `Declined`.

```mermaid
stateDiagram-v2
    [*] --> Active: add feed
    [*] --> Candidate: discovered from a link/web article (M7)
    Candidate --> Active: follow
    Candidate --> Declined: don't suggest (deferred)
    Declined --> Candidate: revisit (mechanism open)
    Active --> Paused: pause
    Paused --> Active: resume
    Active --> Removed: remove
    Paused --> Removed: remove
    Removed --> Active: add again
    Declined --> Active: add again
```

"Suggested feed" is a query, not a state: a `candidate` feed with at least N saved articles (later, also its
profile). M7 (T-032/T-033) lists candidate feeds sorted by saved articles, with no threshold N, and defers
declining. When declining is built:
- **Decline is not a blocklist.** Declining means "don't suggest this feed now". It must be revisitable later
  (e.g. a list of declined feeds, or resurfacing when the signal keeps growing). A blocklist ("never show
  anything from this source", articles included) is a separate concept, if it's wanted at all.
- Whether `declined` is a new feed status or reuses `removed`, and the value of N.
