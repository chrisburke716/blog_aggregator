---
name: merge-check
description: >
  Pre-merge wrap-up for a PR or branch: make sure the tracker, tickets, decision
  log, docs (architecture, testing, README, CLAUDE.md) and the PR description
  match what the branch actually does, carry follow-ups to later tickets, run
  `make check`, then record a pass so the merge hook allows the merge. Edits
  docs and commits them; never merges. Required before merging: the
  PreToolUse hook blocks merges of any PR head this skill has not passed, and
  pushes to main (allowed only for planning/-only changes) likewise.
  Use for "merge check", "ready to merge?", "wrap up this PR", /merge-check.
---

Bring the branch's paper trail up to date with its code, then record that the
current head passed. This skill edits docs and commits them. It never merges,
and it never changes application code: a code problem is reported, not fixed.

## 1. Resolve the target

- Argument is a PR number/URL, or nothing (the current branch's PR).
- **Direct to main** (no PR): planning-only work (every changed file under
  `planning/`) may be committed on `main` and pushed without a PR. The target
  is `origin/main..HEAD` on `main`; skip the PR description item. If anything
  outside `planning/` changed, stop: that work needs a branch and a PR.
- `gh pr view <n> --json number,title,body,headRefName,headRefOid,baseRefName`.
- Check out the PR branch if it isn't checked out. Stop if the working tree
  has uncommitted changes that aren't yours: ask the user.
- Find the ticket id (`T-\d{3}`) in the branch name, PR title/body or commits.
  No ticket: say so, and skip the ticket steps.
- Read the full diff against the base: `git diff <base>...HEAD` and
  `git log <base>..HEAD --format=%s`. Everything below is checked against it.

## 2. Check, and fix what's stale

Go through each item. Fix doc gaps directly. Collect anything that needs a
user decision and ask once, at the end of this step.

**Branch**
- Up to date with the base (`git fetch`, then `git merge-base --is-ancestor
  origin/<base> HEAD`). If not, merge the base in and resolve trivial
  conflicts; ask on anything non-trivial.

**Ticket** (`planning/tickets/<id>-*.md`)
- `status: done` (or the right status if work remains).
- Acceptance checkboxes ticked only for what is actually done and verified.
- Implementation notes say what was built and any deviation from the plan.
- Review outcome recorded if a review ran (what was fixed, what was dropped).
- `## Manual QA` section exists, and every check is ticked or marked as failed with what happened.
  No `/qa` results on the `### /qa checks`: suggest running `/qa` first. Unticked checks (the `### Walkthrough`
  and any "needs you" ones): ask the user whether they ran them. A failed check is a blocker (not ready to merge).
  No section: the change must have nothing to run (docs, planning) and say so.
- Lessons / follow-ups written down.

**Follow-ups**
- Every deferred item, TODO or "later" from the ticket, PR discussion or
  review lands in the ticket that will do it (a "Carried over" section), or
  in a new ticket. Nothing deferred lives only in this PR.

**Tracker** (`planning/TRACKER.md`)
- Ticket row status matches the ticket file; new tickets have rows.
- `Blocked by` columns: remove blockers this PR resolved.
- Milestone status and notes reflect reality.
- Decision log: one dated row per decision made in this PR (library swaps,
  conventions, design changes), with a link to where it's documented.
- Open questions (Q-/D-) answered by this PR get their lean updated or are
  marked resolved.

**Docs vs code**
- `docs/architecture.md`: layout block matches the real tree; layering,
  conventions, data model and stack match what the code does. Any new
  convention the code introduces is written down.
- `docs/testing.md`: test layout and patterns match the tests.
- `README.md`: setup and commands still work as written.
- `CLAUDE.md` (once it exists) and `.claude/skills/*`: still accurate.
- `.env.example` matches the settings in `config.py`.

**PR description**
- Matches the final branch: key decisions, review changes, verification
  (test count). Update it with
  `gh api -X PATCH repos/{owner}/{repo}/pulls/<n> -F body=@<file>`
  (`gh pr edit` can fail on this repo with a Projects-classic GraphQL error).

## 3. Verify and commit

1. Run `make check`. If it fails, stop: report the failure and do not record
   a pass. Direct to main: skip it (nothing it covers changed) and say so.
2. Commit doc changes on the branch (message: "Merge check: update docs for
   <id>") and push. Working tree must be clean afterwards. Direct to main:
   commit but don't push; the push is the merge, done after step 4.

## 4. Record the pass

Only when step 3 succeeded and the tree is clean and pushed (direct to main:
clean, not yet pushed):

```sh
.claude/hooks/record-merge-check.sh
```

This records the current `HEAD` sha. The merge hook allows a merge only when
the PR's head sha (or, for a push to `main`, the pushed sha) has a record, so any later commit (including this skill's
own doc commit, which is why it runs after it) needs a new merge check.

## 5. Report

```
## Merge check: PR #<n> (<id>)
Updated: <file>: <what changed>, one line each (or "nothing stale")
Needs you: <questions or code problems> (or "none")
make check: <pass, N tests>
Recorded: <short sha>. Ready to merge / Not ready: <why>
```
