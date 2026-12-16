---
id: T-015
title: "QA skill: Claude runs the manual QA checks"
milestone: M1
status: in-progress
blocked_by: []
---

## Goal
A post-review QA step that Claude runs itself: start the app, work through the ticket's `## Manual QA`
checklist in a real browser and against the API, and report what passed and failed with evidence. The user
still decides on anything that needs judgment (does it look right?). Replaces most of the manual checking in
workflow step 5 (see CLAUDE.md), so the user's part shrinks to reviewing the QA report and screenshots.

## Scope
- `.claude/skills/qa/SKILL.md`, invoked as `/qa` (argument: PR number or nothing for the current branch):
  - Read the ticket's `## Manual QA` checklist. Missing: write one first, from the diff and the ticket.
  - Start the stack in the background on its own ports and a temp DB (`BLOG_AGG_DATABASE_URL`), so it never
    touches the user's `data/app.db` or the dev servers they have running. Run migrations. Stop everything at
    the end.
  - API checks: `curl` the endpoints, assert status codes and response shape.
  - UI checks: drive a browser, check visible text, roles and focus order, take a screenshot per check, read
    the browser console for errors.
  - Failure cases: stop the backend or point it at a broken DB to see error states; seed data through the API
    (or fixtures once T-008/T-009 exist) for data and empty states.
  - Report: a pass / fail / needs-a-human list, each with evidence (response, screenshot path, console log).
    Write the results into the ticket's checklist, marking what Claude verified versus what still needs the user.
- Workflow: update CLAUDE.md step 5 and the merge-check skill so `/qa` runs before merge-check and the user
  reviews its report instead of running every check.
- A seed or fixture command for realistic data, if T-008/T-009 haven't added one.

## Open questions (resolved)
- **Resolved: Playwright as a library** (frontend dev dependency, headless Chromium), driven by short scripts
  Claude writes per run. Works outside T3 Code, needs no MCP server or session restart, and is the same tool
  real end-to-end tests would use.
- **Resolved: "needs you"** marks checks that depend on taste or real external data; they stay unticked for
  the user. Claude can judge a lot from screenshots, so this should be a short list.
- **Later:** promoting repeat-offender checks to Playwright tests; no ticket yet, docs/testing.md says when.

Original questions:
- Browser driver: Claude in Chrome, T3 Code's preview tools, or Playwright (MCP or a script). Preference:
  whatever works headless and gives screenshots and the console; Playwright is the most portable and doubles
  as the path to real end-to-end tests (docs/testing.md).
- Which checks stay human-only (visual taste, real feeds); how to mark them in the checklist.
- Promote checks that keep finding bugs into Playwright tests in `make check`? (Probably a later ticket.)

## Acceptance
- [ ] `/qa` on a PR runs the ticket's checklist end to end and reports each check with evidence
- [ ] It runs on its own ports and DB, and leaves no processes running afterwards
- [ ] It catches a deliberately broken UI change (e.g. the invisible nav link from T-006's review)
- [ ] CLAUDE.md, merge-check and docs/testing.md describe the new step

## Implementation notes
- `.claude/skills/qa/SKILL.md` + `stack.sh` (`up`, `stop-api`, `start-api`, `down`). The stack runs on :8100 /
  :5273 with a temp DB in `$TMPDIR/blog-agg-qa`, which also holds logs and screenshots.
- `frontend/vite.config.ts`: the dev proxy target reads `BLOG_AGG_API_URL` (via Vite's `loadEnv`, default
  `http://localhost:8000`) so a second dev server can point at the QA backend.
- `stack.sh` backgrounds each server as `(cd dir && exec cmd) </dev/null >log 2>&1 &` and stops by matching
  `--port N` on the command line, then waits until the processes are gone. An earlier version kept a parent
  subshell attached to the caller's stdout, so `$(stack.sh up)` hung forever.
- No seed command: there are no data tables yet. Carried over to T-009.

## Verification
Ran the T-006 checklist through the skill's approach (curl + a Playwright script):
- With the AppBar link override removed from `theme.ts` (T-006's invisible nav link), check 1 failed:
  `Home link rgb(31, 111, 107) on bar rgb(31, 111, 107), contrast 1.00:1`. Restored: 5.92:1, pass.
- It also found two things the user's T-006 run had ticked:
  - **Retry never shows "Retrying…".** TanStack Query v5 resets a query that has no data to `pending` when it
    refetches, so the page swaps back to the skeleton (`status "Checking backend"`) and the disabled
    "Retrying…" button is dead code. Seen with the health request delayed 1.5 s via `page.route`.
  - **Console warning on `/nope`**: TanStack Router warns that no `notFoundComponent` is configured.
- Both fixed in this PR (the user chose to fix here rather than ticket them): `BackendStatus` drops the dead
  `isFetching` / "Retrying…" branch (the test now asserts the skeleton during Retry); the root route gets a
  `notFoundComponent` ("Page not found" + a link home, tested). Re-run: all T-006 checks pass, console clean.
- `stack.sh down` leaves no processes (`pgrep -fl -- '--port (8100|5273)'` empty); `data/app.db` untouched.

## Manual QA
`/qa` itself is what's being tested, so these are for the user (or `/qa` on its own branch, which exercises it).
- [ ] Run `/qa` on this PR: it starts the stack, runs the checks below and annotates them, and afterwards
      `pgrep -fl -- '--port (8100|5273)'` prints nothing.
- [ ] With `make dev` running on :8000, `/qa` still starts (own ports) and `data/app.db`'s modified time is unchanged.
- [ ] http://localhost:5273 (QA stack) or :5173 (dev): stop the API, reload, click Retry with the API back:
      the "Checking backend" skeleton shows briefly, then the green alert. No "Retrying…" label.
- [ ] Open `/nope`: the app bar, a "Page not found" heading and a "Back to articles" link that goes to `/`.
- [ ] Browser console on `/` and `/nope`: no errors or warnings apart from the React DevTools hint.
