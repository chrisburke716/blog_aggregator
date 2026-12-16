#!/usr/bin/env bash
# Isolated app stack for /qa: own ports, own temp DB, never the user's data/app.db or dev servers.
#   stack.sh up         migrate a fresh DB, start API (:8100) and frontend (:5273), wait until both answer
#   stack.sh stop-api   stop only the API (to see the frontend's error states)
#   stack.sh start-api  start the API again on the same DB
#   stack.sh down       stop everything (safe to run twice)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
QA_DIR="${TMPDIR:-/tmp}/blog-agg-qa"
API_PORT=8100
FE_PORT=5273
export BLOG_AGG_DATABASE_URL="sqlite:///$QA_DIR/app.db"

wait_for() { # url, name
  for _ in $(seq 60); do curl -s -o /dev/null "$1" && return 0; sleep 0.5; done
  echo "$2 did not come up; see $QA_DIR/$2.log" >&2; exit 1
}

kill_port() { # every process started with --port <port> (uv run + uvicorn, npx + vite); wait until gone
  pkill -f -- "--port $1" 2>/dev/null || true
  for _ in $(seq 40); do pgrep -f -- "--port $1" >/dev/null || return 0; sleep 0.25; done
  pkill -9 -f -- "--port $1" 2>/dev/null || true
}

start_api() {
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
    rm -rf "$QA_DIR" && mkdir -p "$QA_DIR/screens"
    (cd "$ROOT/backend" && uv run alembic upgrade head >"$QA_DIR/migrate.log" 2>&1)
    start_api
    (cd "$ROOT/frontend" && BLOG_AGG_API_URL="http://localhost:$API_PORT" exec npx vite --port "$FE_PORT" \
      --strictPort) </dev/null >"$QA_DIR/fe.log" 2>&1 &
    wait_for "http://localhost:$FE_PORT/" fe
    echo "QA_DIR=$QA_DIR API=http://localhost:$API_PORT FE=http://localhost:$FE_PORT"
    ;;
  stop-api) kill_port $API_PORT ;;
  start-api) start_api ;;
  down) kill_port $FE_PORT; kill_port $API_PORT; echo "stopped (logs and screenshots kept in $QA_DIR)" ;;
  *) echo "usage: $0 up|stop-api|start-api|down" >&2; exit 2 ;;
esac
