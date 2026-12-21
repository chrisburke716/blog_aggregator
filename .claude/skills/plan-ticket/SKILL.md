---
name: plan-ticket
description: >
  Workflow step 2 (plan and refine): before any code, write the ticket's `## Plan` (build steps, files, tests)
  and `### Open points` (ambiguous user-facing behavior, changes or exceptions to earlier decisions and
  architecture rules), each with a recommendation; settle them with the user and record the answers. Never
  writes code. Use at the start of a ticket, or for "/plan-ticket", "plan T-NNN", "start T-NNN".
---

# plan-ticket

Ends when the user gives the go-ahead to build. Edits only the ticket, `planning/TRACKER.md` and, for settled
decisions, the doc where the decision belongs.

## 1. Set up
- Argument is a ticket id (`T-NNN`) or nothing (take it from the current branch name).
- Not on the ticket's branch: in a T3 worktree (branch `t3/...`), rename it with `git branch -m t-NNN-short-name`;
  otherwise create `t-NNN-short-name` from an up-to-date `main` (CLAUDE.md "Parallel work").
- Set `status: in-progress` in the ticket front matter and its `TRACKER.md` row, and the milestone's status if
  this is its first ticket.

## 2. Read before planning
- `planning/TRACKER.md`: the ticket row, open `Q-`/`D-` questions it touches, the decision log.
- The ticket, including any `## Carried over` section, and the neighbouring tickets in the same milestone (so
  the scope split between them is deliberate, not accidental).
- `docs/architecture.md`, `docs/testing.md`, and the code the ticket touches. Frontend work: load the
  `frontend` skill.

## 3. Write `## Plan` in the ticket
- Numbered build steps, each naming the files it touches and **its tests as behaviors** ("removing a feed
  keeps its articles"), not file names. These are written first in the build (`docs/testing.md` "Tests
  first"), so make each one specific enough to fail before the code exists.
- Say what is user-visible and what isn't (this drives the Manual QA section later).
- Scope to the ticket. Work that belongs to a later ticket goes in that ticket's `## Carried over`, not here.
- Note which open `Q-`/`D-` questions the ticket resolves.

## 4. Write `### Open points`
List only what needs the user:
- User-facing behavior the ticket and docs leave ambiguous.
- Anything that changes an earlier decision (decision log, architecture.md, a `Q-`/`D-` lean) or makes an
  exception to an architecture rule (layers, sync, commits, datetimes, testing rules).
- A choice that is hard to reverse later (schema, public API shape, data deletion).
- Each open `blocked_by` item (a `Q-`/`D-` still open in `TRACKER.md`, a `T-` not done): how to proceed
  (answer it now, take the current lean for this ticket, or wait).

Each point: the question, the options in a line each, and a **Recommend:** with the reason. Technical choices
with one clear answer are not open points: decide them in the plan and move on. If there are none, say so
explicitly ("No architecture exceptions needed").

## 5. Refine with the user
- Show the plan summary and the open points; ask for answers in one round where possible.
- Record each answer in place: `*Settled YYYY-MM-DD: ...*`, then the resulting design. An answer often raises
  follow-on points; add them as new numbered points and ask again.
- A settled decision gets a dated decision-log row in `TRACKER.md`. Behavior that a later ticket implements
  also goes in that ticket's `## Carried over`.
- Phrase carried-over rules as what was decided ("hide articles of removed feeds"), not as the narrower query
  you have in mind ("only active or paused feeds"), which can silently decide more than the user did.
- Stop when every point is settled and the user says go. Then write `*Go-ahead YYYY-MM-DD*` as the last line of
  `## Plan`: `/orchestrate` reads it to tell an approved plan from one still waiting. Don't start building in the
  same turn unless the user asked for that.
