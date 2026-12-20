---
id: T-026
title: "/qa stack per worktree: no port or QA_DIR collisions"
milestone: —
status: todo
blocked_by: []
---

## Goal
Two tickets running `/qa` at the same time in separate worktrees each get their own stack.

## Context
`.claude/skills/qa/stack.sh` uses fixed ports (API :8100, frontend :5273) and a fixed `QA_DIR`
(`$TMPDIR/blog-agg-qa`). During T-025 the T-020 session's stack held :8100, so `up` refused and T-025's run was
done by hand on :8200/:5373. A shared `QA_DIR` would also let one run's `up` wipe the other's DB.

## Scope
- Derive the ports and `QA_DIR` from the worktree (e.g. a short hash of `git rev-parse --show-toplevel`), or
  take an offset; `up`, `down`, `stop-api`, `start-api` all use the same values.
- `/qa` skill text prints and uses the actual ports.

## Carried over
- From T-025 Lessons (2026-12-19).
