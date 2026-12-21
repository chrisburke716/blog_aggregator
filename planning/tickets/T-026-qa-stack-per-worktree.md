---
id: T-026
title: "Parallel worktrees: own ports, data and env per worktree"
milestone: —
status: done
blocked_by: []
---

## Goal
Tickets run in parallel sessions, one git worktree each (T3's worktree option at session start). Each worktree
gets a working app (env, deps, real data) and its own dev and `/qa` ports, so two sessions never collide and
the user can run a ticket's walkthrough from that ticket's worktree.

## Context
`.claude/skills/qa/stack.sh` uses fixed ports (API :8100, frontend :5273) and a fixed `QA_DIR`
(`$TMPDIR/blog-agg-qa`). During T-025 the T-020 session's stack held :8100, so `up` refused and T-025's run was
done by hand on :8200/:5373. A shared `QA_DIR` would also let one run's `up` wipe the other's DB.

`make dev` / `make dev-fe` are fixed to :8000/:5173 too. A fresh worktree has no `backend/.env` (the OpenAI
key), no `.venv`, no `node_modules` and no `data/` (checked on an existing T3 worktree, 2026-12-20), so its
`make dev` would start on an empty DB with scoring off.

## Scope
- Ports and `QA_DIR` derived from the worktree; `make dev`, `make dev-fe` and every `stack.sh` command use them.
- `make worktree-init`: env, data snapshot and deps for a new worktree; run automatically by T3 on worktree
  creation.
- `/qa` skill, CLAUDE.md, README and docs describe the derived ports and the worktree flow.

## Carried over
- From T-025 Lessons (2026-12-19).

## Plan
Tooling only: no app code, no schema, no API change. User-visible: the URLs `make dev` / `make dev-fe` /
`stack.sh up` print in a worktree, and `make worktree-init`. The main checkout keeps :8000/:5173 and :8100/:5273.

1. **`scripts/ports.sh`** (new): prints `API_PORT`, `FE_PORT`, `QA_API_PORT`, `QA_FE_PORT`, `QA_DIR` as
   `KEY=VALUE` lines. Offset `k` = 0 in the main checkout (`git rev-parse --git-dir` equals
   `--git-common-dir`). A worktree's `k` is assigned the first time `ports.sh` runs in it: the lowest value in
   1–99 that no other worktree holds. It is stored in that worktree's own git dir
   (`.git/worktrees/<name>/port-offset`): nothing to gitignore, and `git worktree remove` frees it. Two worktrees
   of this repo never share an offset. Something else on the machine holding a port still fails loudly, because
   the port is busy. Dev = 8000+k / 5173+k, QA = 8100+k / 5273+k (the ranges can't overlap),
   `QA_DIR=$TMPDIR/blog-agg-qa-$k`. Checks (no shell test harness; logged in the Build log):
   - in the main checkout it prints 8000/5173/8100/5273;
   - in a throwaway worktree it prints other ports, the same ones on every run;
   - a second throwaway worktree gets the next free offset;
   - after the first worktree is removed, a new one reuses its offset.
2. **Makefile**: `dev` and `dev-fe` read the ports from `scripts/ports.sh`. `dev-fe` passes `--port $FE_PORT
   --strictPort` and `BLOG_AGG_API_URL=http://localhost:$API_PORT` (the proxy target `vite.config.ts` already
   reads). Uvicorn and Vite print their own URLs, so nothing else is needed to show them. Checks:
   - `make dev` + `make dev-fe` in the main checkout still serve on :8000/:5173, and `/api` goes through the
     proxy;
   - in the throwaway worktree, at the same time, they serve on its ports and its proxy reaches its own API.
3. **`stack.sh`** reads the QA ports and `QA_DIR` from `scripts/ports.sh`, and `up` prints them. Check:
   `stack.sh up` in the main checkout and in the throwaway worktree at the same time both come up, each
   `/api/health` answers, and `down` in one leaves the other running.
4. **`make worktree-init`**, which refuses in the main checkout:
   - Symlinks `backend/.env` to the main checkout's copy. If that copy doesn't exist, it says so and goes on.
   - Snapshots the main checkout's `data/app.db` with `sqlite3 ".backup"` (safe while the DB is in use, WAL
     included), then runs `make migrate`, so the branch's migrations apply only to the copy. It refuses to
     overwrite an existing worktree `data/app.db`. To refresh the snapshot, delete it and run init again.
   - Runs `make install`.

   Register it as a T3 project setup script for blog_aggregator (outside the repo, through T3's project
   settings), so every new T3 worktree runs it. Checks:
   - init in the throwaway worktree gives a working app: `.env` is linked, `/api/feeds` lists the main
     checkout's feeds, and the main checkout's DB is untouched;
   - a second run doesn't overwrite the snapshot;
   - run in the main checkout, it refuses.
5. **Docs**:
   - `/qa` SKILL.md: wherever it hard-codes :8100/:5273/:8000/:5173, say "the URLs `stack.sh up` printed" and
     "the dev URLs", including the leftover-process check.
   - CLAUDE.md: commands, plus a short "Parallel work" note: one T3 worktree per session, name the branch
     `t-NNN-…` (or rename it at `/plan-ticket`), init runs automatically, and walkthroughs use the URLs
     `make dev-fe` prints.
   - README, `docs/architecture.md` (the dev proxy line), `docs/testing.md` (the `/qa` ports).
   - `.env.example`: no change, since the ports aren't settings.
   - Update the worktree memory. Check: `grep` finds no stale fixed-port text in skills or docs, except where it
     names the main checkout's defaults.
6. **Verify**: remove the throwaway worktree, then run `make check`.

Resolves no `Q-`/`D-`. No architecture exceptions needed.

### Open points
1. Scope: widen T-026 from the `/qa` stack to the whole worktree setup, or split it?
   *Settled 2026-12-20: widen. It's one mechanism (`ports.sh`), shared by dev and QA.*
2. Data for a worktree's dev server: a snapshot of main's DB, a shared DB, or empty plus fixtures?
   *Settled 2026-12-20: snapshot. It gives real data for walkthroughs, and a branch migration can't touch main.
   It goes stale, so re-run init to refresh it.*
3. Where this ticket's work happens. *Settled 2026-12-20: in the main checkout, on branch `t-026-worktree-stacks`
   (nothing else is running in parallel).*

No other open points. Technical choices made above: init refuses to overwrite an existing snapshot, and
`QA_DIR` is keyed on `k`. Offsets are assigned, not hashed (2026-12-20, at the user's request to cut collisions):
a hash of the path clashed about 3% of the time with three worktrees; an assigned offset never clashes.
Known limit: two worktrees running `ports.sh` for the first time in the same instant could both pick the same
offset. Add a lock only if that ever happens (the `ports.sh` code gets a `shortcut:` comment).

*Go-ahead 2026-12-20*

## Build log
**Step 1** `scripts/ports.sh`. Red: `scripts/ports.sh` → `no such file or directory` (exit 127). Green, with
two throwaway worktrees: main prints 8000/5173/8100/5273 and `QA_DIR=$TMPDIR/blog-agg-qa-0`; wt1 → 8001/5174 on
both runs; wt2 → 8002/5175; after `git worktree remove wt1`, a new wt3 reuses 8001 and wt2 keeps 8002; with
`TMPDIR` unset, `QA_DIR=/tmp/blog-agg-qa-0`. Existing worktrees (the T3 one, `blog_aggregator-ai-planning`) get an
offset the first time they run it.
**Step 2** Makefile `dev` / `dev-fe` read `scripts/ports.sh`. Red, in worktree wt2 with the old Makefile while
the user's `make dev`/`make dev-fe` held :8000/:5173 in main: `make dev` → `[Errno 48] Address already in use`,
and `make dev-fe` slid to :5174 while still proxying to main's :8000 (the wrong API). Green: wt2 serves on
:8002/:5175, and `curl :5175/api/feeds` returns `[]` (wt2's own empty DB) while `:5173/api/feeds` still returns
main's feeds. In main, `make -n` expands to `--port $API_PORT` / `--port $FE_PORT --strictPort`, and `ports.sh`
gives 8000/5173 there. The user's running servers were left alone, so the main checkout's live run under the new
Makefile happens in the walkthrough.
**Step 3** `stack.sh` reads its QA ports and `QA_DIR` from `ports.sh`. Red, using the old script: with main's
stack up, wt2's `up` printed `port 8100 is busy`. Green: main's stack came up on :8100/:5273 with `blog-agg-qa-0`,
and wt2's on :8102/:5275 with `blog-agg-qa-2`. All four `/api/health` (direct and through the proxy) returned 200.
`down` in wt2 left main's :8100 answering. After both `down`s, nothing was left running.
**Step 4** `make worktree-init` (`scripts/worktree-init.sh`). Red, in a fresh worktree with the old Makefile: `No
rule to make target 'worktree-init'`. Green, in the same fresh worktree (no `.env`, `.venv`, `node_modules` or
`data/` before):
- `backend/.env` is linked to main's;
- the snapshot has the same 11 feeds and 1316 documents as main;
- `make dev` there (on :8001) lists 11 feeds;
- `get_settings()` in the worktree points `database_url` and `log_dir` at the worktree's `data/`, and the key
  loads through the link;
- a second run keeps `.env` and `data/app.db` ("kept");
- in the main checkout it refuses (exit 1).

The init also warns if the linked `.env` sets `BLOG_AGG_DATABASE_URL` or `BLOG_AGG_LOG_DIR`, since that would
share the path again; main's `.env` sets only the key. Registered as the T3 project script "Worktree init"
(`make worktree-init`, `runOnWorktreeCreate: true`). Until this merges, worktrees created from `main` don't have
the target, so the script fails there.
**Step 5** Docs. Red: `grep` found fixed :8000/:5173/:8100/:5273 in the `/qa` SKILL.md (5 places), CLAUDE.md,
README, architecture.md and testing.md. Changes:
- `/qa` SKILL.md uses the URLs `up` printed, including in the leftover-process check.
- CLAUDE.md gets `make worktree-init` and a "Parallel work" section.
- README, architecture.md and testing.md say where worktree ports come from.
- Not in the plan: `/plan-ticket` setup now renames a T3 `t3/...` branch to `t-NNN-...` instead of creating one.
- The worktree memory is updated.

Green: the `grep` hits left only name the main checkout's defaults.
**Step 6** Verify. The throwaway worktrees are removed (`git worktree list` shows only the three existing ones).
`make check` is green: ruff clean, pyright 0 errors, 237 backend and 111 frontend tests passed.

## Review
`/multi-review` of PR #23. Reviewers: bugs, ponytail and spec; frontend was skipped (no `frontend/` changes).
Verdict: ready after fixes. Fixed in `fe808bb`, each one re-checked in a throwaway worktree:
- **worktree-init only warned when the linked `.env` set `BLOG_AGG_DATABASE_URL`** (bugs, high), then migrated
  that shared DB, which could be main's. It now exits 1 before installing or migrating. Check: a fake `.env`
  with the URL is refused.
- **`eval "$(ports.sh)"` exits 0 when `ports.sh` fails** (bugs and ponytail). The Makefile now assigns first
  (`p=...; eval "$p"`), so a failure stops the recipe. Check: `p="$(false)" && eval "$p" && echo` prints
  nothing.
- **An interrupted snapshot was kept on every re-run** (bugs). The backup now goes to `data/app.db.tmp` and is
  `mv`'d into place only when it finishes.
- **A failed migrate had no way out** (bugs). It now prints "delete data/app.db* and re-run". Check: setting a
  fake `alembic_version` in the snapshot prints the hint and exits 1.
- **The `/qa` SKILL.md used `$QA_DIR`/`$QA_API`/`$QA_FE`, which are never set in the agent's shell** (bugs).
  `up` now prints `QA_DIR=… QA_API=… QA_FE=…`, and the skill says to prefix commands with that line or use the
  values directly.
- **Offsets of worktrees deleted with `rm -rf` stayed taken** (bugs, low). `ports.sh` now runs
  `git worktree prune` before reading offsets. Check: after a worktree's directory was moved away, the next new
  worktree reused its offset.
- **No guard comments on the 99 cap and `--strictPort`** (spec). Both have one now.

Dropped:
- The `/plan-ticket` branch-rename change is outside the Scope list (spec, q). Kept: it is one line, and the
  worktree flow this ticket sets up needs it.
- `make install` runs before the snapshot, though the plan lists it last (spec, nit). Kept: migrate needs the
  deps. Noted here instead of in the Build log.

### Lessons
- With shell tooling there are no unit tests, so the failure paths only got exercised once reviewers named them.
  Next time, put the failure paths in the plan's checks (bad input, interrupted run, re-run after failure), not
  only the happy path.
- Reviewers can't see T3 project settings, so the setup-script registration can only be checked by hand. It is
  in the walkthrough.

## Manual QA
This change is tooling only, with no app UI, so the checks run the scripts against real worktrees. Throwaway
worktrees go under a temp dir and are removed afterwards.

### Walkthrough
1. [x] In the main checkout, stop your running servers and run `make dev` and `make dev-fe`. Expected: the same
   as before, API on :8000 and frontend on :5173 showing your feeds.
2. [x] In T3, start a new session with the worktree option. Expected: the "Worktree init" setup script runs and
   ends with the migrate output (the link to `backend/.env`, the deps and the `data/app.db` snapshot).
3. [x] In that worktree's terminal, run `make dev` and `make dev-fe`. Expected: they print other ports (for
   example :8001/:5174), the main checkout's servers keep running, and the new frontend shows your feeds (from
   the snapshot).
4. [x] In that worktree, add or remove a feed. Expected: the main checkout's app at :5173 doesn't change.
5. [x] When done, remove the worktree (T3's delete or `git worktree remove`). Expected: the next new worktree
   reuses its ports.

### /qa checks
/qa run 2026-12-20 at ce96935:
1. [x] `scripts/ports.sh` in the main checkout prints 8000/5173/8100/5273 and `QA_DIR=…/blog-agg-qa-0`. (QA: printed 8000/5173/8100/5273, `QA_DIR=$TMPDIR/blog-agg-qa-0`)
2. [x] Two new worktrees get distinct offsets (1, 2, or the lowest free ones), stable across runs. (QA: worktree a → 8001, worktree b → 8002, the same on a second run)
3. [x] `make worktree-init` in the main checkout exits 1 with "this is the main checkout". (QA: `this is the main checkout; worktree-init is for other worktrees`, make Error 1)
4. [x] `make worktree-init` in a fresh worktree links `.env` and creates `data/app.db` with main's feed count;
   a second run says "kept" twice. (QA: exit 0, `linked backend/.env -> …/blog_aggregator/backend/.env`, 11 feeds in the snapshot (main has 11), second run printed "kept" twice)
5. [x] With a worktree `.env` that sets `BLOG_AGG_DATABASE_URL`, init exits 1 before migrating. (QA: make Error 1 with the shared-path message, no `data/app.db` created)
6. [x] A worktree's `make dev` / `make dev-fe` serve its own DB: `curl <fe>/api/feeds` differs from main's when
   the worktree's DB is empty. (QA: worktree b served :8002/:5175, `curl :5175/api/feeds` → `[]`, main's :5173 → 11 feeds)
7. [x] The main checkout's QA stack and a worktree's QA stack run at once; `down` in one leaves the other up. (QA: main's stack on :8100/:5273 (`blog-agg-qa-0`) and worktree a's on :8101/:5274 (`blog-agg-qa-1`), all four health 200; after a's `down`: 8100 200, 8101 000)
8. [x] After everything is torn down, no `--port` process is left from any of these runs, and `git worktree list`
   shows only the original worktrees. (QA: `pgrep` for the ports used came back empty; `git worktree list` showed the three original worktrees)

Explainer: ~/explainers/2026-12-20-T-026-parallel-worktrees.html at df66512

## Outcome
All Scope items are done. The plan changed in three ways:
- port offsets are assigned, not hashed (settled at the plan gate);
- `make install` runs before the snapshot (migrate needs the deps);
- `/plan-ticket` renames T3's `t3/...` branch.

The user's walkthrough passed, including T3 running "Worktree init" on a real new worktree. Nothing was deferred.
The `shortcut:` in `ports.sh` (two worktrees assigning an offset at the same instant) is a known limit, not a
follow-up.
