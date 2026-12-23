---
id: T-035
title: "Flaky test: article load error Retry"
milestone: —
status: todo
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
