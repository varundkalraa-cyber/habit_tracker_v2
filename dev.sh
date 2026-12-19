#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
BACKEND_DIR="$ROOT_DIR/habit_tracker/backend"
FRONTEND_DIR="$ROOT_DIR/habit_tracker/frontend"

if [ ! -x "$PYTHON_BIN" ]; then
  echo "Error: Python virtual environment not found at $PYTHON_BIN" >&2
  echo "Create it and install backend dependencies first:" >&2
  echo "  python3 -m venv .venv" >&2
  echo "  .venv/bin/pip install -r habit_tracker/requirements.txt" >&2
  exit 1
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "Error: npm is not installed or not on PATH." >&2
  exit 1
fi

if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
  echo "Error: Frontend dependencies not found at $FRONTEND_DIR/node_modules" >&2
  echo "Install them first:" >&2
  echo "  cd habit_tracker/frontend && npm install" >&2
  exit 1
fi

echo "Applying database migrations (alembic upgrade head)..."
(cd "$BACKEND_DIR" && "$PYTHON_BIN" -m alembic upgrade head)

BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  trap - INT TERM EXIT
  echo ""
  echo "Stopping Habit Tracker dev servers..."
  if [ -n "$BACKEND_PID" ] && kill -0 "$BACKEND_PID" 2>/dev/null; then
    kill "$BACKEND_PID" 2>/dev/null || true
  fi
  if [ -n "$FRONTEND_PID" ] && kill -0 "$FRONTEND_PID" 2>/dev/null; then
    kill "$FRONTEND_PID" 2>/dev/null || true
  fi
  wait 2>/dev/null || true
}

trap cleanup INT TERM EXIT

echo "Starting FastAPI backend on http://127.0.0.1:8000 ..."
(cd "$BACKEND_DIR" && exec "$PYTHON_BIN" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000) &
BACKEND_PID=$!

echo "Starting Vite frontend on http://localhost:5173 ..."
(cd "$FRONTEND_DIR" && exec npm run dev) &
FRONTEND_PID=$!

wait -n "$BACKEND_PID" "$FRONTEND_PID"
