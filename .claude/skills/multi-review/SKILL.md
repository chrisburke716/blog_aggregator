---
name: multi-review
description: >
  Run several independent reviews of a PR or branch in parallel subagents
  (code-review, ponytail-review, ticket/architecture fidelity, and a frontend
  review when frontend/ changes), then merge, dedupe, verify and rank the
  findings into what is worth addressing. Report only; changes nothing.
  Use for "multi-review", "review this PR thoroughly", /multi-review.
---

Review a change with several independent reviewers, then act as the lead
reviewer: merge their findings and decide which are worth addressing.
This skill reports only. It never edits code, commits or posts PR comments.

## 1. Resolve the target

- Argument is a PR number/URL, a branch, or nothing. Nothing: the current
  branch against `main` (if the branch has no commits ahead of `main`, use
  uncommitted changes instead).
- Get the diff and changed-file list once:
  - PR: `gh pr view <n> --json title,body,headRefName,baseRefName` and `gh pr diff <n>`.
  - Branch: `git diff main...<branch>` and `git log main..<branch> --format=%s`.
- Find the ticket id (`T-\d{3}`) in the branch name, PR title/body or commit
  subjects. Its file is `planning/tickets/<id>-*.md`. No ticket found: say so
  and the ticket reviewer checks architecture only.
- Empty diff: stop and say there is nothing to review.

## 2. Launch the reviewers

Launch these in parallel, in a single message, as `general-purpose` Agent
subagents (foreground). Give every subagent: the target (PR number or
`main...<branch>`), the PR title/description or commit subjects, the ticket
path, and the **Reviewer contract** below verbatim.

| Reviewer | Runs when | Prompt core |
|---|---|---|
| `bugs` | always | Invoke the Skill tool with skill `code-review` and args `medium <target>`. It must not use `--comment` or `--fix`. |
| `ponytail` | always | Invoke the Skill tool with skill `ponytail:ponytail-review` on the target. |
| `spec` | always | The **Spec reviewer** brief below. |
| `frontend` | any changed file under `frontend/` | The **Frontend reviewer** brief below, scoped to the `frontend/` files. |

### Reviewer contract (paste into every subagent prompt)

> Review only. Do not edit files, commit, push, or post PR comments.
> Read the code around the diff when you need to confirm something.
> End your reply with a `FINDINGS` block, one finding per line, exactly:
> `<file>:<line> | <bug|risk|gap|nit|q> | <high|med|low> | <problem>. <fix>.`
> where `gap` means missing behavior the ticket or design requires, and the
> third field is your confidence that it is real. Mark defects that predate
> this change with `(pre-existing)` at the end. No findings: `FINDINGS: none`.

### Spec reviewer brief

> Check that the change does what was planned, not whether the code is
> clean (other reviewers cover that). Read the ticket file, `docs/architecture.md`
> and `planning/TRACKER.md`, then the diff.
> - Scope: is every item in the ticket's Scope list done? Flag missing items
>   as `gap`. Flag work outside the scope (scope creep) as `q`.
> - Architecture: does the change follow the decisions in `docs/architecture.md`
>   (layering, sync vs async, data model, storage, stack choices)? Quote the
>   decision a finding breaks.
> - Open questions (Q-xx) the ticket names: does the change answer, ignore or
>   contradict them?
> - Guard comments: a deliberate choice that looks like a mistake (a column
>   that is intentionally not unique, a missing delete method, a quirk worked
>   around) needs a one-line comment saying why, or the next agent will
>   "fix" it. Flag a missing one as `gap` (CLAUDE.md "Code comments").
> - Skip bookkeeping that `/merge-check` owns and runs after this review:
>   ticket/tracker status, decision-log rows, milestone notes, doc sync. Flag a
>   recorded decision only if the code contradicts it.

### Frontend reviewer brief

> Review the `frontend/` changes (Vite + React + TypeScript) as a senior
> frontend engineer would. The repo owner is weaker at frontend, so explain
> each finding's why in one plain sentence. Look for:
> - Correctness in React: effect dependencies and cleanup, stale closures,
>   state that should be derived, missing or unstable `key`s, races between
>   overlapping fetches.
> - Every data fetch handles loading, error and empty states.
> - Safety: HTML from feeds rendered only after sanitizing; no unsanitized
>   `dangerouslySetInnerHTML`; links to external sites use `rel="noopener noreferrer"`.
> - Accessibility: semantic elements over clickable divs, labels on inputs and
>   buttons, keyboard reachable, visible focus, alt text, sufficient contrast.
> - TypeScript: no `any` or unchecked casts at the API boundary; types match
>   the API's responses.
> - Fits the codebase: reuses its existing components, hooks and styling
>   approach instead of adding a parallel one; no new dependency for a few lines.
> Skip pure taste (naming, formatting) unless it hurts readability.

## 3. Merge and weigh

1. Parse each reviewer's `FINDINGS` block. A reviewer that failed or returned
   no block: note it in the report and continue with the rest.
2. Dedupe: findings on the same location (same file, lines within ~5) that
   describe the same problem become one finding listing every reviewer that
   raised it.
3. Verify: for every finding that could land in **Fix before merge**, open the
   code yourself and confirm it is real. Drop it if it is not, and list it
   under Dropped with the reason. Never promote a finding you did not check.
4. Weigh each finding:
   - severity: `bug` and `gap` > `risk` > `q` > `nit`
   - agreement: raised by 2+ reviewers independently ranks higher
   - confidence: the reviewer's high/med/low, overridden by your own check
   - pre-existing defects go to Worth considering at most, unless the change
     makes them worse.
5. Bucket:
   - **Fix before merge:** verified bugs, verified gaps against the ticket,
     risks with a concrete failure.
   - **Worth considering:** real but non-blocking: lean/simplification,
     missing tests, scope questions, med-confidence risks.
   - **Skip:** nits, taste, low-confidence findings you could not confirm,
     and findings that conflict with a recorded architecture decision.

## 4. Report

```
## Multi-review: <target> (<ticket or "no ticket">)
Reviewers: bugs ✓ · ponytail ✓ · spec ✓ · frontend ✓ / skipped (no frontend changes)

### Fix before merge
1. `file:line`: problem. Fix. _[bugs, ponytail]_

### Worth considering
1. ...

### Skip
- `file:line`: one-line reason it is skipped. _[reviewer]_

### Dropped after verification
- `file:line`: what the reviewer claimed, why it is not real.

Verdict: ready to merge / ready after the fixes above / needs rework
```

Keep each finding to one or two lines. Empty buckets say "none". End with
one line on what the review did not cover (e.g. a reviewer that failed, no
ticket found, tests not run).
