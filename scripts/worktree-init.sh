#!/usr/bin/env bash
# Set up a new worktree (T3 runs this on worktree creation): link the main checkout's backend/.env, install
# deps, and give the worktree its own snapshot of main's DB so branch migrations never touch main's.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
common_dir="$(git rev-parse --path-format=absolute --git-common-dir)"
if [ "$(git rev-parse --absolute-git-dir)" = "$common_dir" ]; then
  echo "this is the main checkout; worktree-init is for other worktrees" >&2; exit 1
fi
main="$(dirname "$common_dir")"

if [ -e backend/.env ] || [ -L backend/.env ]; then
  echo "backend/.env exists, kept"
elif [ -f "$main/backend/.env" ]; then
  ln -s "$main/backend/.env" backend/.env && echo "linked backend/.env -> $main/backend/.env"
else
  echo "no $main/backend/.env to link; scoring stays off until there is one"
fi
if grep -qE '^BLOG_AGG_(DATABASE_URL|LOG_DIR)=' backend/.env 2>/dev/null; then
  echo "backend/.env sets BLOG_AGG_DATABASE_URL or BLOG_AGG_LOG_DIR: this worktree would share (and migrate) that" \
    "path. Give the worktree its own backend/.env without them, then re-run." >&2
  exit 1
fi

make install

if [ -e data/app.db ]; then
  echo "data/app.db exists, kept (delete data/app.db* and re-run to refresh the snapshot)"
elif [ -f "$main/data/app.db" ]; then
  # .backup includes the WAL, safe while live; the temp name keeps an interrupted copy from being "kept" next run.
  mkdir -p data && sqlite3 "$main/data/app.db" ".backup data/app.db.tmp" && mv data/app.db.tmp data/app.db
  echo "data/app.db: snapshot of $main/data/app.db"
else
  echo "no $main/data/app.db; starting with an empty DB"
fi
make migrate || {
  echo "migrate failed (main's DB may be on a revision this branch lacks): delete data/app.db* and re-run" >&2
  exit 1
}
