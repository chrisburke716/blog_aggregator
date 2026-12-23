---
id: T-035
title: "Flaky test: article load error Retry"
milestone: —
status: in-progress
blocked_by: []
---

## Problem
`frontend/src/routes/article.test.tsx` › "a load error shows an alert, and Retry loads it again" failed once in
`make check` on 2026-12-23 (PR #29, a planning-only branch), then passed 3/3 alone and in a full re-run:
`expect(element).toBeInTheDocument()` failed.

## Likely cause (unconfirmed)
After Retry, the test waits for the loading spinner (`findByRole('status', { name: 'Loading article' })`), but
the mocked response only takes `delay(50)`. Under full-suite load, the spinner can show and go between
`findBy` polls, so the test misses it. The sibling test "a refetch failing after a success…" has the same pattern.

## Scope
- Reproduce (e.g. a loop of full `make check` runs, or a CPU-loaded vitest run) and confirm which assertion fails.
- Make the loading state deterministic instead of time-based: hold the response open until the test has seen
  the spinner (a promise the handler awaits, resolved after the assertion), in both tests.
- Grep other tests for `delay(` followed by a transient-state assertion and fix the same pattern.
- Add the pattern to `docs/testing.md` or the frontend skill if it's general.

## Plan
Test-only change; nothing user-visible, so Manual QA will say there's nothing to run.

Every site where an MSW handler `delay(...)`s so a test can catch a transient state:

| File | Test | Transient assertion |
|---|---|---|
| `routes/article.test.tsx` | load error → Retry | `Loading article` spinner |
| `routes/article.test.tsx` | refetch failing after success | `Retrying…` disabled |
| `routes/allFeeds.test.tsx` | load error → Retry | `Loading articles` spinner |
| `routes/allFeeds.test.tsx` | refetch failing after success | `Retrying…` disabled |
| `routes/allFeeds.test.tsx` | Refresh disabled while it runs | `Refreshing…` disabled (sync `getBy` after the click) |
| `routes/allFeeds.test.tsx` | list busy while next page loads | `aria-busy="true"`, Save disabled (sync `getBy`) |
| `routes/suggestions.test.tsx` | skeleton while loading | `Loading articles` skeleton |

Not changed: `AddFeedButton.test.tsx`'s `delay(50)` slows the refetch so a wrong implementation would flash
"not followed"; it asserts an absence, and a slower machine only makes that check stricter.

1. **Reproduce.** Run the frontend suite in a loop under CPU load (parallel busy processes) until the article
   test fails, and log which assertion failed and how many runs it took. If it won't fail in ~30 runs, log
   that and go on: the race is visible in the code.
2. **`hold()` helper + article tests.** `src/test/hold.ts`: `hold()` returns `{ wait, release }`; a handler
   `await wait` and the test calls `release()` after asserting the transient state. Convert both article
   tests. Tests (behaviors unchanged): "Retry after a load error shows the loading state, then the article";
   "Retry after a failed refetch shows Retrying…, then the article". Proof: the step-1 load loop passes with
   no failures.
3. **Other sites.** Convert the five `allFeeds` and `suggestions` sites in the table the same way. Proof: same
   load loop, no failures.
4. **Docs.** One rule in the frontend skill's Testing section and `docs/testing.md` Frontend: to assert a
   loading/pending state, hold the response with `hold()` instead of `delay()`.

### Open points
None. No architecture exceptions needed; resolves no `Q-`/`D-`.

*Go-ahead 2026-12-23*

## Build log
**Step 1** Reproduced: the full frontend suite, run 15 times next to 12 busy `yes` processes on 8 cores, failed
once (run 10). The failure was `article.test.tsx:121`, the `Loading article` spinner assertion: `findByRole`
returned the spinner, and it was gone by the time `toBeInTheDocument` ran. That confirms the likely cause.

**Step 2** Added `src/test/hold.ts` and switched both article tests over to it. There's no red run: this fixes
a flaky test, so step 1's loaded failure stands in for one. Proof: `article.test.tsx` passed 30 times out of
30 under the same load.

**Step 3** Switched the other five sites in `allFeeds.test.tsx` and `suggestions.test.tsx` to `hold()`. The
only `delay(` left in `src/` is the deliberate one in `AddFeedButton.test.tsx`. Proof: the full suite ran 20
times under the step-1 load, and no `hold()` test failed. Two runs (1 and 13) did fail elsewhere, with a
different cause: `RemoveFeedButton` "confirming removes the feed…" twice (`findByRole('button', 'Remove
feed')` hit its 1 s timeout), and `AddFeedButton` "adding a feed…" once (it hit the 5 s test timeout). Those
are plain timeouts under a 2.5× CPU overload, not a passing state slipping between polls. They didn't show in
step 1's 15 runs, and nothing points to them failing in a normal `make check`, so they're left alone here. Carried to T-036.

**Step 4** Added the `hold()` rule to `docs/testing.md` (Frontend) and the frontend skill's Testing section.

## Review
`/multi-review` of PR #30, four reviewers (bugs, ponytail, spec, frontend). Verdict: ready after one fix.

Fixed:
- The two flakes that showed only under load weren't tracked anywhere, which breaks CLAUDE.md's rule that
  deferred work goes into a ticket. All four reviewers flagged it. They're now
  [T-036](T-036-load-timeouts-feed-button-tests.md).

Dropped:
- (bugs, med) "If the loading-state check fails, `release()` never runs, so the request stays held, and the
  Retrying… tests skip `focusManager.setFocused(undefined)`." This only happens after a test has already
  failed. The frontend reviewer checked: each test gets a fresh `QueryClient`, `afterEach(server.resetHandlers)`
  drops the held handler, and a promise that never settles doesn't hang Vitest. The focus leak existed before
  this change too.

### Lessons
- Repro under load first, then fix: the load loop both confirmed the cause and gave the proof for the fix.
  The same loop also turned up a second, unrelated class of failure. A loaded loop belongs in any
  flaky-test ticket.
- Deferred findings go into a ticket while building, not after review: all four reviewers caught this one.

## Manual QA
Nothing to run: the change is test code and docs only, and the app behaves exactly as before. The proof is the
load loops in the Build log plus `make check`. So there's no walkthrough, no `/qa` run and no explainer.
