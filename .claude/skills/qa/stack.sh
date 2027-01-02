#!/usr/bin/env bash
# Isolated app stack for /qa: own ports, own temp DB, never the user's data/app.db or dev servers.
#   stack.sh up         migrate a fresh DB, start API and frontend, wait until both answer, print their URLs
#                       (ports from scripts/ports.sh: :8100/:5273 in the main checkout, per-worktree elsewhere)
#   stack.sh stop-api   stop only the API (to see the frontend's error states)
#   stack.sh start-api  start the API again on the same DB
#   stack.sh start-api broken-db   start the API on a DB path it can't open (health -> 503, database: false)
#   stack.sh down       stop everything (safe to run twice)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
eval "$(cd "$ROOT" && scripts/ports.sh)"
API_PORT=$QA_API_PORT
FE_PORT=$QA_FE_PORT
export BLOG_AGG_DATABASE_URL="sqlite:///$QA_DIR/app.db"
export BLOG_AGG_POLL_FEEDS=false  # never fetch real feeds from a QA stack
export BLOG_AGG_LOG_DIR="$QA_DIR/logs"
export BLOG_AGG_NOTES_DIR="$QA_DIR/notes"  # never the real vault

wait_for() { # url, name
  for _ in $(seq 60); do curl -s -o /dev/null "$1" && return 0; sleep 0.5; done
  echo "$2 did not come up; see $QA_DIR/$2.log" >&2; exit 1
}

kill_port() { # our uvicorn/vite (and their uv/npx parents) started with --port <port>; wait until gone
  local pat="(uvicorn|vite).* --port $1( |\$)"
  pkill -f -- "$pat" 2>/dev/null || true
  for _ in $(seq 40); do pgrep -f -- "$pat" >/dev/null || return 0; sleep 0.25; done
  pkill -9 -f -- "$pat" 2>/dev/null || true
}

start_api() {
  # A directory is not an openable SQLite file, so every DB query fails.
  [ "${1:-}" = broken-db ] && export BLOG_AGG_DATABASE_URL="sqlite:///$QA_DIR"
  (cd "$ROOT/backend" && exec uv run uvicorn blog_aggregator.main:create_app --factory --port "$API_PORT") \
    </dev/null >>"$QA_DIR/api.log" 2>&1 &
  wait_for "http://localhost:$API_PORT/api/health" api
}

case "${1:-}" in
  up)
    for port in $API_PORT $FE_PORT; do
      if lsof -ti "tcp:$port" -sTCP:LISTEN >/dev/null; then
        echo "port $port is busy (left over from a previous run? try: $0 down)" >&2; exit 1
      fi
    done
    rm -rf "$QA_DIR" && mkdir -p "$QA_DIR/screens" "$QA_DIR/notes"
    trap 'kill_port $FE_PORT; kill_port $API_PORT' EXIT  # a failed `up` leaves nothing running
    (cd "$ROOT/backend" && uv run alembic upgrade head >"$QA_DIR/migrate.log" 2>&1) \
      || { echo "migration failed; see $QA_DIR/migrate.log" >&2; exit 1; }
    start_api
    # --bypass-lock: Vite refuses a second dev server per project, and the user's `make dev-fe` may be running.
    (cd "$ROOT/frontend" && BLOG_AGG_API_URL="http://localhost:$API_PORT" exec npx vite --port "$FE_PORT" --bypass-lock \
      --strictPort) </dev/null >"$QA_DIR/fe.log" 2>&1 &
    wait_for "http://localhost:$FE_PORT/" fe
    trap - EXIT
    echo "QA_DIR=$QA_DIR QA_API=http://localhost:$API_PORT QA_FE=http://localhost:$FE_PORT"
    ;;
  stop-api) kill_port $API_PORT ;;
  start-api) start_api "${2:-}" ;;
  down) kill_port $FE_PORT; kill_port $API_PORT; echo "stopped (logs and screenshots kept in $QA_DIR)" ;;
  *) echo "usage: $0 up|stop-api|start-api [broken-db]|down" >&2; exit 2 ;;
esac
