#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────
# dev.sh — Start / Stop the AI Ops Control Room (backend + frontend)
#
# Usage:
#   ./scripts/dev.sh start   # launch backend (8741) + frontend (5790)
#   ./scripts/dev.sh stop    # gracefully stop both
#   ./scripts/dev.sh status  # show running state
#   ./scripts/dev.sh restart # stop then start
# ──────────────────────────────────────────────────────────
set -euo pipefail

# ── Resolve project root (one level up from scripts/) ──
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# ── Configuration ──
BACKEND_PORT=8741
FRONTEND_PORT=5790
PID_DIR="$PROJECT_ROOT/.pids"
BACKEND_PID="$PID_DIR/backend.pid"
FRONTEND_PID="$PID_DIR/frontend.pid"
BACKEND_LOG="$PID_DIR/backend.log"
FRONTEND_LOG="$PID_DIR/frontend.log"
VENV_DIR="$PROJECT_ROOT/.venv"

# ── Colors ──
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
CYAN='\033[0;36m'
NC='\033[0m'

info()  { echo -e "${CYAN}[info]${NC}  $*"; }
ok()    { echo -e "${GREEN}[ok]${NC}    $*"; }
warn()  { echo -e "${YELLOW}[warn]${NC}  $*"; }
err()   { echo -e "${RED}[error]${NC} $*"; }

# ── Helpers ──
is_running() {
  local pidfile="$1"
  [[ -f "$pidfile" ]] && kill -0 "$(cat "$pidfile")" 2>/dev/null
}

kill_tree() {
  # Kill a process and all its children (uvicorn --reload / pnpm dev spawn child processes)
  local pid="$1"
  # Find all descendant PIDs (children, grandchildren, ...)
  local children
  children=$(pgrep -P "$pid" 2>/dev/null || true)
  for child in $children; do
    kill_tree "$child"
  done
  kill "$pid" 2>/dev/null || true
}

kill_pid() {
  local pidfile="$1" name="$2"
  if is_running "$pidfile"; then
    local pid
    pid=$(cat "$pidfile")
    # Kill entire process tree (parent + children)
    kill_tree "$pid"
    # Wait up to 5 seconds for graceful exit
    for _ in {1..10}; do
      kill -0 "$pid" 2>/dev/null || break
      sleep 0.5
    done
    # Force kill the tree if still alive
    if kill -0 "$pid" 2>/dev/null; then
      kill -9 "$pid" 2>/dev/null || true
      local remaining
      remaining=$(pgrep -P "$pid" 2>/dev/null || true)
      for child in $remaining; do
        kill -9 "$child" 2>/dev/null || true
      done
    fi
    rm -f "$pidfile"
    ok "$name stopped (pid $pid)"
  else
    rm -f "$pidfile"
    warn "$name is not running"
  fi
}

check_port() {
  local port="$1"
  if lsof -iTCP:"$port" -sTCP:LISTEN -t >/dev/null 2>&1; then
    return 0
  fi
  return 1
}

wait_for_port() {
  local port="$1" name="$2" timeout=30
  for (( i=1; i<=timeout; i++ )); do
    if check_port "$port"; then
      return 0
    fi
    sleep 1
  done
  warn "$name did not start within ${timeout}s — check logs: $3"
  return 1
}

# ── Start ──
do_start() {
  mkdir -p "$PID_DIR"

  # -- Pre-flight checks --
  if is_running "$BACKEND_PID"; then
    warn "Backend already running (pid $(cat "$BACKEND_PID"))"
  fi
  if is_running "$FRONTEND_PID"; then
    warn "Frontend already running (pid $(cat "$FRONTEND_PID"))"
  fi
  if is_running "$BACKEND_PID" && is_running "$FRONTEND_PID"; then
    info "Both services already running. Use '$(basename "$0") restart' to restart."
    return 0
  fi

  # -- Check port availability --
  if ! is_running "$BACKEND_PID" && check_port "$BACKEND_PORT"; then
    err "Port $BACKEND_PORT is already in use by another process"
    err "Run: lsof -iTCP:$BACKEND_PORT -sTCP:LISTEN"
    return 1
  fi
  if ! is_running "$FRONTEND_PID" && check_port "$FRONTEND_PORT"; then
    err "Port $FRONTEND_PORT is already in use by another process"
    err "Run: lsof -iTCP:$FRONTEND_PORT -sTCP:LISTEN"
    return 1
  fi

  # -- Activate Python virtual environment --
  if [[ -d "$VENV_DIR" ]]; then
    info "Activating virtual environment: .venv"
    # shellcheck disable=SC1091
    source "$VENV_DIR/bin/activate"
  else
    warn "No .venv found — using system Python ($(which python3))"
    warn "Create one with: python3 -m venv .venv && source .venv/bin/activate && pip install -r backend/requirements.txt"
  fi

  # -- Start Backend --
  if ! is_running "$BACKEND_PID"; then
    info "Starting backend (uvicorn :$BACKEND_PORT) ..."
    cd "$PROJECT_ROOT"
    nohup "$VENV_DIR/bin/python" -m uvicorn backend.app.main:app \
      --reload --port "$BACKEND_PORT" \
      > "$BACKEND_LOG" 2>&1 &
    echo $! > "$BACKEND_PID"
    ok "Backend launched (pid $!)"
  fi

  # -- Start Frontend --
  if ! is_running "$FRONTEND_PID"; then
    info "Starting frontend (vite :$FRONTEND_PORT) ..."
    cd "$PROJECT_ROOT/frontend"
    nohup pnpm dev > "$FRONTEND_LOG" 2>&1 &
    echo $! > "$FRONTEND_PID"
    ok "Frontend launched (pid $!)"
    cd "$PROJECT_ROOT"
  fi

  # -- Wait for readiness --
  info "Waiting for services to become ready ..."
  wait_for_port "$BACKEND_PORT" "Backend" "$BACKEND_LOG" || true
  wait_for_port "$FRONTEND_PORT" "Frontend" "$FRONTEND_LOG" || true

  echo ""
  echo -e "${GREEN}═══════════════════════════════════════════════${NC}"
  echo -e "${GREEN}  AI Ops Control Room — Running${NC}"
  echo -e "${GREEN}═══════════════════════════════════════════════${NC}"
  echo -e "  Frontend :  ${CYAN}http://localhost:${FRONTEND_PORT}${NC}"
  echo -e "  Backend  :  ${CYAN}http://localhost:${BACKEND_PORT}${NC}"
  echo -e "  API Docs :  ${CYAN}http://localhost:${BACKEND_PORT}/docs${NC}"
  echo -e "  Logs     :  ${YELLOW}.pids/backend.log${NC}  ${YELLOW}.pids/frontend.log${NC}"
  echo -e "${GREEN}═══════════════════════════════════════════════${NC}"
  echo -e "  Stop with:  ${CYAN}./scripts/dev.sh stop${NC}"
  echo ""
}

# ── Helper: kill any remaining process on a port ──
kill_port_orphans() {
  local port="$1" name="$2"
  local pids
  pids=$(lsof -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null || true)
  for pid in $pids; do
    warn "Cleaning orphaned $name process on port $port (pid $pid)"
    kill "$pid" 2>/dev/null || true
  done
  # If any were found, wait briefly then force-kill survivors
  if [[ -n "$pids" ]]; then
    sleep 1
    pids=$(lsof -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null || true)
    for pid in $pids; do
      kill -9 "$pid" 2>/dev/null || true
    done
  fi
}

# ── Stop ──
do_stop() {
  info "Stopping services ..."
  kill_pid "$FRONTEND_PID" "Frontend"
  kill_pid "$BACKEND_PID" "Backend"

  # Clean up any orphaned child processes still holding ports
  kill_port_orphans "$BACKEND_PORT" "backend"
  kill_port_orphans "$FRONTEND_PORT" "frontend"

  ok "All services stopped"
}

# ── Status ──
do_status() {
  echo -e "${CYAN}AI Ops Control Room — Status${NC}"
  echo "────────────────────────────────"
  if is_running "$BACKEND_PID"; then
    ok "Backend   running  (pid $(cat "$BACKEND_PID"), port $BACKEND_PORT)"
  else
    warn "Backend   stopped"
  fi
  if is_running "$FRONTEND_PID"; then
    ok "Frontend  running  (pid $(cat "$FRONTEND_PID"), port $FRONTEND_PORT)"
  else
    warn "Frontend  stopped"
  fi
}

# ── Main ──
case "${1:-}" in
  start)   do_start ;;
  stop)    do_stop ;;
  restart)
    do_stop
    # Wait until both ports are actually free before restarting
    info "Waiting for ports to be released ..."
    for (( i=1; i<=20; i++ )); do
      if ! check_port "$BACKEND_PORT" && ! check_port "$FRONTEND_PORT"; then
        break
      fi
      sleep 0.5
    done
    if check_port "$BACKEND_PORT" || check_port "$FRONTEND_PORT"; then
      err "Ports still occupied after 10s — aborting restart"
      exit 1
    fi
    do_start
    ;;
  status)  do_status ;;
  *)
    echo "Usage: $(basename "$0") {start|stop|restart|status}"
    exit 1
    ;;
esac
