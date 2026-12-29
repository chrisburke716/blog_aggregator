---
id: T-036
title: "Test timeouts under CPU load: feed add/remove tests"
milestone: —
status: in-progress
blocked_by: []
---

## Problem
Found while building T-035. The full frontend suite was run 20 times next to 12 busy `yes` processes on 8 cores.
Two runs failed, both in tests T-035 didn't touch:
- `RemoveFeedButton.test.tsx` › "confirming removes the feed and returns to All feeds without it" failed
  twice: `findByRole('button', { name: 'Remove feed' })` hit its 1 s timeout.
- `AddFeedButton.test.tsx` › "adding a feed opens its page…" failed once: it hit the 5 s test timeout.

These are plain timeouts on a slow machine, not a passing state slipping between polls (T-035's race). None of
them has failed in a normal `make check`.

## Scope
- Decide whether it's worth fixing at all: it only shows under a 2.5× CPU overload. If `make check` or CI ever
  shows one of these failures, it is.
- If so: find what makes these two tests slow (each renders the full route tree and does several round trips),
  and either trim the work or raise the timeout for them alone (or for everything, with
  `configure({ asyncUtilTimeout })` in `src/test/setup.ts`), whichever is the smaller honest fix.

## Plan
Findings while planning (2026-12-29):
- CI has never failed on these tests. Its only three failed runs were T-014's CI setup and a stale
  `schema.d.ts` on T-027. A normal `make check` has never failed on them either. The ticket's "only if CI shows
  it" bar is not met.
- The two tests that failed are the **first test in their file**: 1.1 s (Remove) and 1.7 s (Add) on an idle
  machine, against 0.3–0.5 s for the tests after them. The first test pays the cold start (the route tree, MUI
  and the first render). Under 2.5× load that is about 3 s, which is past the 1 s `findBy` default (Remove) and
  close to the 5 s test timeout (Add). Every other test file that renders through `renderRoute` has the same
  cold start, so raising the timeout for these two tests alone would just move the flake to another file.
- Trimming the work isn't worth it: the cold start is module loading and the first MUI render, not something
  these tests do too much of.

Nothing here is user-visible. It is test config only.

Build steps (only if open point 1 is settled as "fix"):
1. **Reproduce (red).** Run the frontend suite 10 times next to 12 `yes` processes, as T-035 did. Log the
   failures in `## Build log`. If none of the 10 runs fails, log that too and go on: the change is still sized
   by the numbers above.
2. **Raise the timeouts for the whole suite.** In `frontend/src/test/setup.ts`, add
   `configure({ asyncUtilTimeout: 3000 })` from `@testing-library/react`. In `frontend/vite.config.ts` `test`,
   add `testTimeout: 15000`. Both get a one-line comment giving the reason (cold start under load). A passing
   test runs exactly as fast as before: the limits only matter to a test that is already failing, which now
   takes 3 s instead of 1 s to report.
3. **Verify.** Run the same 10 loaded runs again: no timeouts. `make check` green. Add a line to
   `docs/testing.md` Frontend and the frontend skill's Testing section: the suite-wide limits are raised for
   cold starts under load, so don't raise a single test's timeout to fix a load flake.

### Open points
1. **Fix it, or close it as won't-fix?**
   - Fix: steps 1–3 above. Two config lines. Cost: a broken `findBy` takes 3 s to fail instead of 1 s.
   - Won't-fix: set the ticket to `done` with this finding and change nothing. Reopen if CI ever shows the
     failure.
   - **Recommend: fix.** The ticket's bar isn't met, but the fix is two lines. GitHub's CI runners have fewer
     cores than this machine, and a load flake costs a re-run plus debugging time each time it happens.
   - *Settled 2026-12-29: fix.*
2. **Suite-wide or just these two tests?**
   - Suite-wide: `asyncUtilTimeout` in setup, `testTimeout` in the vitest config.
   - Only these two: pass `{ timeout }` to their `findBy` and the test call.
   - **Recommend: suite-wide.** The cause is the first test in any file, not these two. The ticket already
     names it as the smaller honest fix.
   - *Settled 2026-12-29: suite-wide.*

No architecture exceptions needed.

*Go-ahead 2026-12-29*

## Build log
**Step 1** Red: 10 frontend suite runs next to 12 `yes` processes on 8 cores (load average ~30–40, other
sessions were busy too). 4 of 10 runs failed: 1, 42, 11 and 10 tests. That's far more than T-035 saw, and it
spread across most route-tree test files (feed, article, library, follow, import, refresh), not just the two
feed button tests. The failures were both kinds: `findBy` hitting 1 s (`Unable to find role="button" and name
"Remove feed"`), and the 5 s test timeout (52 tests). This confirms it is a suite-wide cold start, not these two
tests.

**Step 2** `configure({ asyncUtilTimeout: 3000 })` in `src/test/setup.ts` and `testTimeout: 15000` in
`vite.config.ts`, each with a one-line reason, as planned.

**Step 3** The same 10 loaded runs: 9 passed. One run failed one test (`feed.test.tsx` › "paging keeps the
feed", `findBy` past 3 s). By then the load average had reached 217 on 8 cores (~27×), well past the ticket's
2.5×. So: 1 failed test in 10 runs, down from 64. Kept 3 s as planned: a limit that survives 27× would hide real
waits. `make check` green. Added the rule to `docs/testing.md` Frontend and the frontend skill's Testing
section.

## Review
`/multi-review` on PR #44 (bugs, ponytail, spec, frontend). No fix-before-merge findings.
- Fixed: the `setup.ts` comment gave the loaded cold start as "~3 s", the same as the limit, which reads as no
  headroom. Reworded to the reason: it blows past the 1 s default, and 3 s covers it without hiding real waits.
  (bugs, spec, frontend)
- Dropped: raise `asyncUtilTimeout` to 5 s (bugs). That would undo the settled 3 s. The one miss left happened at
  ~27× load, not the ticket's 2.5×.
- Dropped: a test that hangs outside the async utils now takes 15 s to fail, not 5 s (bugs, nit). That's the
  accepted trade.
- Verified by the frontend reviewer: only one copy of `@testing-library/dom` is installed, so `configure` reaches
  every query. No test passes its own `timeout`. No test uses `waitFor` to prove something never appears, so no
  passing test gets slower.

### Lessons
- The red run showed far more than the ticket described (64 failed tests in many files, not 2), but the machine
  was also loaded by other sessions. A load test on a shared dev machine isn't controlled. Next time, record the
  load average next to each run, as was done here for the "after" runs.
- The ticket framed the problem around two tests. The fix was suite-wide config. Planning-time timing (the first
  test in each file being 3–5× slower) found the real cause before any code. Measure first, then size the fix.

## Manual QA
Nothing to run in the app: the change is frontend test config and docs only, and the app behaves the same. Its
proof is the 10-run loaded comparison in `## Build log` (64 failed tests before, 1 after at ~27× load) and a green
`make check`. No walkthrough, no `/qa` checks, no explainer.
