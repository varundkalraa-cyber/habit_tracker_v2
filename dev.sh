#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
BACKEND_DIR="$ROOT_DIR/habit_tracker/backend"
FRONTEND_DIR="$ROOT_DIR/habit_tracker/frontend"
BACKEND_ENV_FILE="$BACKEND_DIR/.env"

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

has_frontend_env_var() {
  local var_name="$1"
  if [ -n "${!var_name:-}" ]; then
    return 0
  fi
  local env_file
  for env_file in "$FRONTEND_DIR/.env" "$FRONTEND_DIR/.env.local"; do
    if [ -f "$env_file" ]; then
      local line value
      line="$(grep -E "^[[:space:]]*${var_name}[[:space:]]*=" "$env_file" | tail -n 1 || true)"
      if [ -n "$line" ]; then
        value="${line#*=}"
        value="$(printf '%s' "$value" | sed -E 's/^[[:space:]]+//; s/[[:space:]]+$//; s/^"(.*)"$/\1/; s/^'\''(.*)'\''$/\1/')"
        if [ -n "$value" ]; then
          return 0
        fi
      fi
    fi
  done
  return 1
}

MISSING_FRONTEND_VARS=()
for var_name in VITE_SUPABASE_URL VITE_SUPABASE_PUBLISHABLE_KEY; do
  if ! has_frontend_env_var "$var_name"; then
    MISSING_FRONTEND_VARS+=("$var_name")
  fi
done

if [ "${#MISSING_FRONTEND_VARS[@]}" -gt 0 ]; then
  echo "Error: Missing required frontend Supabase environment variable(s): ${MISSING_FRONTEND_VARS[*]}" >&2
  echo "Create habit_tracker/frontend/.env from the template and fill in your Supabase project values:" >&2
  echo "  cp habit_tracker/frontend/.env.example habit_tracker/frontend/.env" >&2
  echo "  # Set VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY" >&2
  exit 1
fi

if [ -f "$BACKEND_ENV_FILE" ]; then
  echo "Loading backend environment from $BACKEND_ENV_FILE ..."
  set -a
  # shellcheck disable=SC1090
  source "$BACKEND_ENV_FILE"
  set +a
fi

if [ -z "${SUPABASE_URL:-}" ] && { [ -z "${SUPABASE_JWKS_URL:-}" ] || [ -z "${SUPABASE_JWT_ISSUER:-}" ]; }; then
  echo "Warning: SUPABASE_URL is not set in the environment or $BACKEND_ENV_FILE." >&2
  echo "Authenticated API requests will return 503 until SUPABASE_URL is configured." >&2
  echo "  cp habit_tracker/backend/.env.example habit_tracker/backend/.env" >&2
fi

echo "Applying database migrations (alembic upgrade head)..."
(cd "$BACKEND_DIR" && "$PYTHON_BIN" -m alembic upgrade head)

BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  trap - INT TERM EXIT
  echo ""
  echo "Stopping Habit Tracker dev servers..."
  for pid in "$BACKEND_PID" "$FRONTEND_PID"; do
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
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
