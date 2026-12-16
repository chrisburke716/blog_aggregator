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
- [x] `/qa` on a PR runs the ticket's checklist end to end and reports each check with evidence
- [x] It runs on its own ports and DB, and leaves no processes running afterwards
- [x] It catches a deliberately broken UI change (e.g. the invisible nav link from T-006's review)
- [x] CLAUDE.md, merge-check and docs/testing.md describe the new step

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
  - **Retry never shows "Retrying…"** in the checklist's scenario (backend down from the start). TanStack
    Query v5 resets a query that has no data to `pending` when it refetches, so the page swaps back to the
    skeleton (`status "Checking backend"`). Seen with the health request delayed 1.5 s via `page.route`.
  - **Console warning on `/nope`**: TanStack Router warns that no `notFoundComponent` is configured.
- Fixed in this PR (the user chose to fix here rather than ticket them): the root route gets a
  `notFoundComponent` ("Page not found" + a link home, tested). For Retry, the code was right after all (see
  Review): only the T-006 checklist's expectation was wrong. Tests now cover both Retry paths. Re-run: all
  T-006 checks pass, console clean.
- `stack.sh down` leaves no processes (`pgrep -fl -- '--port (8100|5273)'` empty); `data/app.db` untouched.

## Review (multi-review on PR #5)
Fixed:
- **I removed live code.** I had deleted the "Retrying…" / `disabled={isFetching}` branch as dead, but it runs
  when a refetch fails *after* a success (the query keeps its data and stays in `error`, e.g. after a tab
  refocus). Restored, with a test for that path; the frontend skill now describes both Retry paths.
- `stack.sh`: the kill pattern is anchored to `(uvicorn|vite).* --port N`; a failed migration says where its log
  is; a failed `up` stops whatever it started; new `start-api broken-db` for the ticket's "broken DB" failure
  case (health returns 503, `database: false`).
- SKILL.md no longer uses `timeout` (not on stock macOS).
- `vite.config.ts`: `||` so an empty `BLOG_AGG_API_URL` falls back to :8000.

Dropped:
- `process.env` instead of `loadEnv` in `vite.config.ts`: the config is typechecked without Node types, so
  `process` doesn't typecheck; `loadEnv` avoids adding `@types/node`.
- `import.meta.dirname` for `loadEnv`: same typing problem; `make dev-fe` and `/qa` both start Vite in `frontend/`.

Added after review (user request): Manual QA now has a happy-path `### Walkthrough` for the user and
`### /qa checks` for Claude (CLAUDE.md step 5, the qa and merge-check skills, docs/testing.md).

## Lessons
- I called the Retry branch dead after checking one scenario. "Never runs" claims need every path that reaches
  the code; the reviewer caught it by asking how else the query could get into `error`.
- `/qa` earned its keep on its first run: two T-006 checks the user had ticked were wrong or incomplete.
  Transient states (a label shown for 100 ms) are easy to tick without seeing them.
- `$(script)` hangs if the script leaves a background child attached to its stdout. Background servers with
  `(cd dir && exec cmd) </dev/null >log 2>&1 &`.
- Editing docs by finding the first `## Heading` string clobbered this ticket once (the heading text also
  appeared in the Scope). Anchor on `\n## Heading\n`, and diff before committing.

## Manual QA

### Walkthrough
- [ ] Run `/qa` on this PR. Expect: it starts the stack, runs the `/qa checks` below, writes pass/fail/needs-you
      notes next to each with evidence, gives you a short report with screenshot paths, and stops the stack.
- [ ] Open one of the screenshots it lists (in `$TMPDIR/blog-agg-qa/screens/`). Expect: the app as the check saw it.
- [ ] With `make dev` + `make dev-fe` running, open http://localhost:5173/nope. Expect: the app bar, a "Page not
      found" heading and a "Back to articles" link that takes you to the home page.

### /qa checks
/qa run 2026-12-15 at 7bde744; re-run 2026-12-16 at 57cbe97, same results:
- [x] After `/qa`, `pgrep -fl -- '--port (8100|5273)'` prints nothing, and `data/app.db`'s modified time is unchanged. (QA: pgrep empty after `down`; app.db mtime `Dec 12 13:41:34` before and after)
- [x] `/qa` starts while `make dev` is running on :8000 (it uses its own ports). (QA: `up` succeeded with :8000 and :5173 held by `nc` listeners standing in for the dev servers; `/api/health` on :8100 → `200 {"ok":true,"database":true}`)
- [x] Home with the API down: skeleton, then a red "Backend unavailable" alert. Click Retry with the API back
      (never succeeded before): the "Checking backend" skeleton shows briefly, then the green alert. (QA: skeleton, red alert, skeleton during the delayed retry, green; $TMPDIR/blog-agg-qa/screens/3a-down.png, 3b-retry-skeleton.png)
- [x] Home loaded OK, then the API goes down and the tab regains focus: red alert. Click Retry with the API back:
      the button reads "Retrying…" and is disabled, then the green alert. (QA: refocus via `visibilitychange` → "Backend unavailable (502)"; Retry → disabled "RETRYING…"; then green; 4a-refocus-down.png, 4b-retrying.png)
- [x] `stack.sh start-api broken-db`: the home page shows "Backend unavailable (503)". (QA: shown; 5-broken-db.png)
- [x] `/nope`: app bar, "Page not found" h1, "Back to articles" link to `/`. (QA: h1 and nav present, link href `/`, clicking it shows "Articles"; 6-notfound.png)
- [x] Browser console on `/` and `/nope`: no errors or warnings apart from the React DevTools hint. (QA: none)
