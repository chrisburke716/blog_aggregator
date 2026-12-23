---
id: T-036
title: "Test timeouts under CPU load: feed add/remove tests"
milestone: —
status: todo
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
