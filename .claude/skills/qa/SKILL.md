---
name: qa
description: Run a ticket's `## Manual QA` checklist against the real app: start an isolated stack (own ports, temp DB), check the API with curl and the UI with a headless Playwright browser (screenshots, console), then write pass / fail / needs-you results with evidence into the ticket. Use after /multi-review and before /merge-check, or for "/qa", "run the QA checks", "test it in the browser".
---

Run the manual QA checks yourself, so the user only reviews the report and the checks that need a human.
Never touches the user's `data/app.db` or their `make dev` / `make dev-fe` servers. Changes no application code: a
failed check is reported, not fixed.

## 1. Find the checklist
- Argument is a PR number, or nothing (current branch). Find the ticket id (`T-\d{3}`) in the branch name
  or PR title, and read `planning/tickets/<id>-*.md`.
- No `## Manual QA` section, or one without a `### Walkthrough` and a `### /qa checks` list: write or split it
  first from the ticket and the diff (CLAUDE.md workflow step 6). A section saying there is nothing to run:
  stop and say so.
- Run the `### /qa checks`. The walkthrough belongs to the user: don't tick or annotate it. If a
  walkthrough step would fail, that shows up as a failed `/qa` check covering the same behavior.
- Read the checklist's steps as written for the user's setup (`make dev`, `make dev-fe`) and map them to
  the QA stack's URLs below.

## 2. Start the stack
```sh
.claude/skills/qa/stack.sh up         # fresh temp DB, migrated; starts API + frontend, prints QA_DIR, API and FE URLs
.claude/skills/qa/stack.sh stop-api   # for error states: the frontend stays up, /api returns 502
.claude/skills/qa/stack.sh start-api  # same DB
.claude/skills/qa/stack.sh start-api broken-db  # (after stop-api) DB can't be opened: /api/health -> 503
.claude/skills/qa/stack.sh down       # always, even when a check fails or the run is aborted
```
Ports and `QA_DIR` come from `scripts/ports.sh`. The main checkout gets :8100/:5273 and `$TMPDIR/blog-agg-qa-0`;
each other worktree gets its own, so parallel runs don't collide. `up` prints a line `QA_DIR=… QA_API=… QA_FE=…`.
Shell variables don't carry over between tool calls, so start each command that uses `$QA_DIR`, `$QA_API` or
`$QA_FE` with that line, or put the values in directly. `QA_DIR` holds the DB, `api.log`, `fe.log` and `screens/`. `up` refuses to start if a port is
busy: run `down` and retry.

Seed realistic data offline with `BLOG_AGG_DATABASE_URL=sqlite:///$QA_DIR/app.db make seed-fixtures` (after `up`):
the feeds in `backend/tests/fixtures/feeds` with their documents (full posts and stubs). Startup refresh is off
on the QA stack, and refreshing a `fixture://` feed records a fetch error, so never expect it to fetch. An empty
DB covers the empty states.

## 3. Run the checks
- **API checks:** `curl -s -i` against `$QA_API` (or through the proxy at `$QA_FE` when the check is
  about the proxy). Assert the status code and the JSON shape; quote both as evidence.
- **UI checks:** write one Playwright script per run in the scratchpad and run it from `frontend/` so
  `playwright` resolves: `cd frontend && node --input-type=module < <script>.mjs`. In it:
  - `chromium.launch()` (headless), one page; collect `console` and `pageerror` events from the start.
    "Executable doesn't exist" means the browser isn't installed: `cd frontend && npx playwright install chromium`.
  - Find elements the way tests do: `getByRole`, `getByText`, `getByLabel`. Wait with `.waitFor()`, never
    fixed sleeps. `isVisible()` doesn't wait: right after a click it reads the page before React re-renders.
  - Colors and visibility: read `getComputedStyle` for the text color and the background behind it and
    compute the WCAG contrast ratio (fail below 4.5:1). "Visible" means readable, not just present in the DOM.
  - Focus: `document.activeElement` and its `outlineStyle` after `keyboard.press('Tab')`.
  - What is on screen right now, as roles and names: `await page.getByRole('main').ariaSnapshot()`.
  - Transient states (a "Retrying…" label, a spinner) usually flash by too fast to see. Slow the request
    first: `page.route('**/api/<path>', async (r) => { await new Promise((ok) => setTimeout(ok, 1500)); await
    r.continue(); })`, then `unrouteAll()`. Same trick with `r.fulfill({ status: 500 })` for one-off errors.
  - Canvas (`/graph`): the fixture feeds have no links, so serve a real graph with `page.route('**/api/feeds/graph',
    (r) => r.fulfill({ json }))` (JSON saved from the worktree's dev API). Wait ~25 s for the layout to settle. Find a
    node by moving the mouse over a grid with a ~25 ms wait per point and reading `.float-tooltip-kap` (the library
    hit-tests on its next frame). Compare a hash of `getImageData` before and after to tell that hover/pin changed it.
  - Screenshot every check: `page.screenshot({ path: '$QA_DIR/screens/<n>-<slug>.png' })`.
  - Print one line per check (`PASS|FAIL <n> <what you saw>`) and the collected console at the end.
- **Look at the screenshots** (Read the PNG). Computed styles can pass while the page looks wrong.
- **Error states:** `stack.sh stop-api` in the middle of the script (`execSync` from `node:child_process`),
  then reload; `start-api` to recover.
- **Console:** fail on any error or warning except Vite's `[vite]` debug lines and React's DevTools hint.

## 4. Decide each check
- **pass:** you saw the expected result, with evidence.
- **fail:** you saw something else. Record what you saw. A fail blocks the merge (CLAUDE.md step 6).
- **needs you:** the check depends on taste ("looks right", spacing, color choice), on real external data
  (live feeds), or on something the headless browser can't do. Say why, and attach the screenshot.

## 5. Write the results
Stop the stack (`stack.sh down`) and confirm nothing is left: `pgrep -fl -- '--port (<api port>|<fe port>)'`, with the ports `up` printed, is empty.

In the ticket's `### /qa checks` list, under a line `/qa run <date> at <short sha>:`, annotate every check:
- pass: tick it and append `(QA: <evidence>)`
- fail: leave it unticked and append `(QA FAIL: <what you saw>)`
- needs you: leave it unticked and append `(needs you: <why>; <screenshot path>)`

Then report:
```
## QA: <id> at <short sha>
Pass: N · Fail: N · Needs you: N
1. FAIL <check>: <what you saw>. <screenshot>
2. NEEDS YOU <check>: <why>. <screenshot>
Screenshots: <QA_DIR>/screens/
```
Commit the ticket change ("QA results for <id>") when the run is on a PR branch. Screenshots stay in
`QA_DIR`; they are evidence for this run, not repo content.
