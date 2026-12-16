---
name: orchestrate
description: >
  Run a ticket through the CLAUDE.md workflow from wherever it is to the next user gate (plan, QA, merge),
  composing the step skills (/plan-ticket, pr-description, /multi-review, /qa, /merge-check). Resumable: it
  detects the stage from the ticket, branch and PR. `status` mode only reports. Never merges. Use for
  "/orchestrate T-NNN", "orchestrate", "run T-NNN", "continue the ticket", "where is T-NNN?".
---

# orchestrate

This skill owns only **sequencing, stage detection and gates**. What each step does lives in CLAUDE.md
"Workflow" and the step skills: read and follow them, don't restate them here.

## 1. Target
- `/orchestrate T-NNN`, `/orchestrate` (ticket from the current branch name), or `/orchestrate status [T-NNN]`.
- Read the ticket and its `TRACKER.md` row. Branch: `git branch -a --list '*t-NNN-*'` (local or remote; the local
  one is deleted after merge). PR: `gh pr list --head <branch> --state all --json number,state,headRefOid`.

## 2. Detect the stage
First row that matches wins. "Plan step N is built" means the ticket's `## Build log` has an entry starting
`**Step N**`. Every plan step gets one, verification steps included; a part carried to another ticket is noted
in the entry and doesn't hold the step open.

| # | State | Next |
|---|---|---|
| 1 | ticket `done` and its PR merged | report done, stop |
| 2 | no `t-NNN-*` branch, or no `## Plan` in the ticket | step 1–2: `/plan-ticket` → **gate: plan** |
| 3 | `## Plan` has no `*Go-ahead YYYY-MM-DD*` line | **gate: plan** |
| 4 | a plan step isn't built | step 3: build the lowest unbuilt step, then the rest |
| 5 | no PR for the branch | step 4: open it |
| 6 | no `## Review` section | step 5: `/multi-review`, fix, record, Lessons |
| 7 | no `## Manual QA`, or its `/qa checks` have no `/qa run ... at <sha>` line for the current head | step 6: write it, run `/qa` |
| 8 | a `/qa checks` item marked `QA FAIL` | back to fixing (step 5 rules), then row 7 again |
| 9 | an unticked walkthrough or needs-you item | **gate: QA** |
| 10 | no merge-check record for the PR head (`$(git rev-parse --git-common-dir)/merge-check/<sha>`) | step 7: `/merge-check` → **gate: merge** |
| 11 | merge-check recorded for the head | **gate: merge** |

A section that says there is nothing to run (Manual QA for a docs-only change) satisfies its row.

Open `blocked_by` items (a `Q-`/`D-` still open in `TRACKER.md`, a `T-` not done): `/plan-ticket` raises each as
an open point, so the plan gate settles it. Never build past one.

`status` mode changes nothing and prints:
```
## <id>: row <n> (<state>)
Evidence: <one line per signal checked>
Next: <what a run would do, up to which gate>
```

## 3. Run to the next gate
Work through the rows from the detected one, in one go:
- Follow CLAUDE.md's step and the step skill for each row. Start each Build log entry with `**Step N**`.
- Commit and push after each step, so a re-run resumes from durable state.
- **Review findings:** fix "Fix before merge" and "Worth considering"; never "Skip". Record both fixed and
  dropped in the ticket (step 5).
- PR bodies: one line per paragraph or bullet (GitHub renders newlines).

**Early stop.** If building or fixing turns up something that would have been an open point (ambiguous
user-facing behavior, an exception to an earlier decision or an architecture rule, a hard-to-reverse choice the
plan didn't make), stop: add it to `### Open points` with a recommendation, remove the go-ahead line, and report
it as **gate: plan**. Don't guess past it.

Never merge, never skip a gate, never answer an open point for the user.

## 4. Gate report
```
## <id>: gate: <plan | QA | merge> (<early stop: reason>, if any)
Ran: <step>: <outcome> (<short sha>), one line each since the last gate (or "nothing")
You: <exactly what to answer, run or decide>
Next: /orchestrate <id> after that
```
