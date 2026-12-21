#!/usr/bin/env bash
# Ports and /qa dir for this checkout, as KEY=VALUE lines. The main checkout uses offset 0 (:8000/:5173,
# /qa :8100/:5273); each other worktree gets the lowest free offset in 1-99, kept in its own git dir so
# `git worktree remove` frees it.
set -euo pipefail

git_dir="$(git rev-parse --absolute-git-dir)"
common_dir="$(git rev-parse --path-format=absolute --git-common-dir)"

if [ "$git_dir" = "$common_dir" ]; then
  k=0
elif [ -f "$git_dir/port-offset" ]; then
  k="$(cat "$git_dir/port-offset")"
else
  # shortcut: two worktrees assigning at the same instant can pick the same offset; add a lock if that happens.
  git worktree prune  # frees the offsets of worktrees deleted without `git worktree remove`
  taken="$(cat "$common_dir"/worktrees/*/port-offset 2>/dev/null || true)"
  # k < 100 keeps dev ports (8000+k, 5173+k) below the /qa ranges (8100+, 5273+).
  for k in $(seq 99); do grep -qx "$k" <<<"$taken" || break; done
  grep -qx "$k" <<<"$taken" && { echo "no free port offset (99 worktrees?)" >&2; exit 1; }
  echo "$k" >"$git_dir/port-offset"
fi

echo "API_PORT=$((8000 + k))"
echo "FE_PORT=$((5173 + k))"
echo "QA_API_PORT=$((8100 + k))"
echo "QA_FE_PORT=$((5273 + k))"
tmp="${TMPDIR:-/tmp}"
echo "QA_DIR=${tmp%/}/blog-agg-qa-$k"
