# Habit Tracker

Full-stack Habit Tracker with a FastAPI + SQLAlchemy + Alembic backend (`habit_tracker/backend`) and a React + Vite + TypeScript + Tailwind CSS frontend (`habit_tracker/frontend`).

## Prerequisites

- Python 3.12+
- Node.js 20+ and `npm`

## First-Time Setup

```bash
# 1. Create Python virtual environment and install backend dependencies
python3 -m venv .venv
.venv/bin/pip install -r habit_tracker/requirements.txt

# 2. Install frontend dependencies
cd habit_tracker/frontend
npm install
cd ../..
```

## Running Locally

### Quick Start (Recommended)

Run the root dev script, which applies Alembic migrations and starts both FastAPI (`http://127.0.0.1:8000`) and Vite (`http://localhost:5173`, proxying `/api` to the backend):

```bash
./dev.sh
```

Press `Ctrl+C` to stop both servers cleanly.

### Manual Startup

Database migrations are explicit (not run automatically on server startup).

1. **Apply migrations and start the backend:**

   ```bash
   cd habit_tracker/backend
   ../../.venv/bin/python -m alembic upgrade head
   ../../.venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

2. **Start the frontend (in a second terminal):**

   ```bash
   cd habit_tracker/frontend
   npm run dev
   ```

Open `http://localhost:5173` in your browser.

## Running Tests & Checks

### Backend

```bash
cd habit_tracker/backend
../../.venv/bin/pytest
```

### Frontend

```bash
cd habit_tracker/frontend
npx tsc --noEmit
npm test
npm run build
```

## Configuration

Backend environment variables (all have safe local development defaults in `habit_tracker/backend/app/config.py`):

- `DATABASE_URL` — defaults to `sqlite:///habit_tracker/backend/habit_tracker.db`
- `APP_TIMEZONE` — IANA timezone name (default: `UTC`)
- `APP_ENV` — `development` (default) or `production`
- `SUPABASE_URL` — Supabase project URL (e.g. `https://<project-ref>.supabase.co`); derives `SUPABASE_JWKS_URL` and `SUPABASE_JWT_ISSUER` when unset. Required (or both `SUPABASE_JWKS_URL` and `SUPABASE_JWT_ISSUER`) when `APP_ENV=production`
- `SUPABASE_JWKS_URL` — optional override for the Supabase JWKS endpoint (default: `<SUPABASE_URL>/auth/v1/.well-known/jwks.json`)
- `SUPABASE_JWT_ISSUER` — optional override for the expected JWT `iss` claim (default: `<SUPABASE_URL>/auth/v1`)
- `SUPABASE_JWT_AUDIENCE` — expected JWT `aud` claim (default: `authenticated`)
- `CORS_ORIGINS` — comma-separated list of allowed origins (default: `http://localhost:5173,http://127.0.0.1:5173`)
