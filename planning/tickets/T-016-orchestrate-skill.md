---
id: T-016
title: "Orchestrate skill: run a ticket through the workflow"
milestone: —
status: in-progress
blocked_by: []
---

## Goal
One entry point, `/orchestrate T-NNN`, that takes a ticket through the CLAUDE.md workflow by composing the
existing step skills (`/plan-ticket`, `pr-description`, `/multi-review`, `/qa`, `/merge-check`) instead of
duplicating them. It stops at the points that belong to the user. The step skills stay usable on their own.

## Plan

Design rule: **orchestrate owns only sequencing, state detection and gates.** What each step does stays in
CLAUDE.md's workflow and the step skills; orchestrate points at them instead of restating them, so changing a
step (e.g. making test-first mandatory or not after T-009) never needs an orchestrate edit.

What's user-visible: a new `/orchestrate` command. Nothing in the app changes.

1. **Durable go-ahead marker** in `/plan-ticket`: when the user says go, it writes `*Go-ahead YYYY-MM-DD*` as the
   last line of `## Plan`. Without it, "plan approved" can't be told apart from "plan written, waiting" after an
   interruption.
2. **`.claude/skills/orchestrate/SKILL.md`**, invoked as `/orchestrate T-NNN` (or nothing: current branch's
   ticket), and `/orchestrate status T-NNN` (report only, changes nothing).
   - **Detect the stage** from durable state, first match wins:

     | State | Next |
     |---|---|
     | ticket `done` and PR merged | nothing: report done |
     | no branch, or no `## Plan` | step 1–2: `/plan-ticket` → **gate: plan** |
     | `## Plan` without the go-ahead marker | **gate: plan** (show unsettled open points) |
     | go-ahead, plan steps without a `## Build log` entry | step 3: build the next unlogged step |
     | built, no PR | step 4: open PR (`pr-description` for the body, PR bodies not hard-wrapped) |
     | PR, no `## Review` section | step 5: `/multi-review`, fix, record, Lessons |
     | no `## Manual QA`, or `/qa checks` without a `/qa run` line at the current head | step 6: write it, `/qa` |
     | unticked walkthrough or needs-you checks, or a QA fail | **gate: QA** (a fail goes back to fixing) |
     | no merge-check record for the PR head | step 7: `/merge-check` → **gate: merge** |
     | merge-check recorded | **gate: merge** |
   - **Run** from the detected stage to the next gate in one go, committing and pushing after each step so a
     re-run resumes cleanly.
   - **Early stop**: if building or fixing hits something that would have been an open point (new ambiguous
     behavior, an exception to an earlier decision or architecture rule), stop, add it to `### Open points`, and
     wait. This keeps the plan gate's purpose when reality diverges from the plan.
   - **Gate report**: where it stopped, what ran since the last gate (one line per step, with commits), and
     exactly what the user needs to do or answer.
   - Never merges (step 8 stays the user's), never skips a gate, never answers an open point itself.
3. **CLAUDE.md**: one line above the workflow list: `/orchestrate T-NNN` runs these steps, stopping at the
   plan, QA and merge gates; each step can still be run by hand.
4. **Verification** (skills are prose, so per testing.md there's no unit test; the check is behavior):
   - `/orchestrate status` on T-008 → "done" (merged).
   - `/orchestrate status` on T-016 at this point → "gate: plan" (no go-ahead yet); after go-ahead and a
     partial build → "step 3, next unlogged step".
   - `/orchestrate status` on T-009 (todo, no branch) → "step 1–2: plan-ticket".
   - Real trial: T-009 run end to end with `/orchestrate`, reviewed in T-009's Lessons (carried over there).

### Open points
1. **Autonomy between the plan and QA gates.** *Settled 2026-12-16: (a), unattended with the early stop. No
   stop after review until a real run shows a need.* Options: (a) run build → PR → review → fixes → QA unattended,
   with the early stop above; (b) also stop after review, before fixing.
   **Recommend (a):** on T-008 that stretch needed nothing from you, and the early stop covers surprises.
2. **Which review findings get fixed unattended?** *Settled 2026-12-16: (b).* Options: (a) only "Fix before merge"; (b) "Fix before merge"
   and "Worth considering"; (c) ask every time.
   **Recommend (b):** that's what you chose on T-008 ("do all that"). "Skip" items are never fixed. Both fixed and
   dropped are recorded in the ticket and listed at the QA gate, so you can push back there.
3. **Stage detection: prose table in the skill, or a script?** *Settled 2026-12-16: prose + `status`.* A script (`stage.sh`) would be deterministic and
   testable, but means parsing markdown sections in shell and a test harness for it.
   **Recommend prose + `/orchestrate status`:** ten rules over a handful of signals is easy for the agent to
   read reliably, and `status` gives a cheap way to check it. Revisit if a run misdetects.
4. **Scope of the trial.** *Settled 2026-12-16: as recommended.* T-016's own PR goes through the steps by hand (orchestrate can't run itself before
   it exists); its first real run is T-009. **Recommend** carrying "run T-009 with `/orchestrate`, review in its
   Lessons" into T-009, together with the existing "review the test-first trial after T-009".

No architecture exceptions: this only touches `.claude/skills/` and CLAUDE.md.

*Go-ahead 2026-12-16*

## Carried over
- From T-008 Lessons: keep the user gate at plan approval (the plan step surfaced the soft-delete decision
  before any schema existed); build → PR → review → fixes ran without needing the user. Test-first trial held
  up, but loose `==` assertions let an enum bug through: the build step should apply testing.md's "assert the
  promised type" rule. Review the trial again after T-009 before encoding it as mandatory.

## Build log
- **Step 1** `/plan-ticket` writes `*Go-ahead YYYY-MM-DD*` as the last line of `## Plan` when the user says go.
  No red run: skills are prose (testing.md exempts declarations/config); behavior is checked in step 4.
- **Step 2** `.claude/skills/orchestrate/SKILL.md`: an 11-row stage table (split the plan's "QA" row into
  "QA FAIL → back to fixing" and "unticked → gate"), run-to-gate rules, early stop, gate report. Build log
  entries must start `**Step N**` so row 4 can tell which plan steps are built.
- **Step 3** CLAUDE.md: one line above the workflow list.
- **Step 4** `/orchestrate status` run by three fresh subagents (each read only the skill):
  - T-008 → row 1, done (ticket `done`, PR #6 merged). Row 1 is what keeps pre-orchestrate tickets (no go-ahead
    line, loose Build log) from reading as stuck at the plan gate.
  - T-016 → row 4, plan step 4 unbuilt (go-ahead present, Build log has Steps 1–3, no PR).
  - T-009 → row 2, `/plan-ticket` → gate: plan (no branch, no Plan).
  - Gaps they reported, fixed in the skill: no `status` output format (each invented one); no way to find the
    branch from the id once the local branch is deleted; unclear when a verification step counts as built,
    or one partly carried to another ticket; `blocked_by` ignored (T-009 has an open Q-08). Open blockers now
    become plan open points.
  - The real end-to-end trial is carried into T-009.

## Review (/multi-review, PR #7)
Reviewers: bugs, ponytail, spec (no frontend changes).

**Fixed**
- Row 7 counted QA as done only at the exact head sha, but `/qa`, `/merge-check`, orchestrate and the user's
  ticks all commit afterwards, so re-runs looped on `/qa` and never reached the merge gate. Now QA is stale only
  when code changed since its sha (`git diff --quiet <sha> HEAD -- . ':!planning' ':!docs'`, checked on T-008's
  history: the merge-check commit alone exits 0). The merge-check record still has to match the exact head.
  [all three]
- Row 8 matched any old `QA FAIL` note, which could loop after a fix. Now only the latest `/qa run` counts.
  [ponytail, spec]
- The QA gate didn't tell the user that ticking walkthrough/needs-you items is how it opens. The gate report
  now says so. [all three]
- PR lookup went through `git branch -a`, whose `remotes/origin/` prefix `gh pr list --head` can't match, and
  which finds nothing once the branch is deleted. Now the PR is found by ticket id in its title (checked: finds
  T-008's merged PR #6), open preferred, closed-unmerged ignored; the branch comes from the PR or
  `for-each-ref` without the prefix. [bugs, spec]
- Row 3 would accept a quoted `*Go-ahead YYYY-MM-DD*` placeholder (this ticket's own plan has one). Now it must
  be the last line of `## Plan` with a real date. [bugs]

**Dropped**
- `blocked_by` rule outside the plan's step 1: it came out of the step 4 verification, is in the Build log and
  the PR body. [spec]

## Lessons
- **`status` checks only tested the states that existed.** All three passed, but no ticket was past QA, so the
  row 7 loop was invisible; three reviewers found it by tracing the commit each step makes. For a state machine,
  verify each transition (what does the next run see after this step commits?), not just today's states.
- **A stage table built from durable state has to account for its own writes.** Every step commits; any rule
  keyed on "the current head" breaks. Key on content (code changed since X) instead.
- **Fresh subagents reading only the skill were a good test of the prose**: each found a real ambiguity I
  couldn't see with the context I had. Worth reusing for skill changes (a skill's "tests").
- **Workflow:** T-009's Lessons should note whether the early stop and the QA gate wording worked in practice.

## Manual QA
Nothing in the app changes, and `/qa` has nothing to run (no stack to start). The walkthrough shows the skill.

### Walkthrough
- [ ] `/orchestrate status T-008` → `row 1 (ticket done and its PR merged)`, Next: nothing.
- [ ] `/orchestrate status T-009` → `row 2`, Next: create the branch and run `/plan-ticket`, up to gate: plan
      (and raise the open Q-08 blocker as an open point).
- [ ] `/orchestrate status T-016` → `row 9`, gate: QA, waiting on these walkthrough items. After you tick them,
      re-running gives `row 10` (needs `/merge-check`).

### /qa checks
None: no app or API change.
