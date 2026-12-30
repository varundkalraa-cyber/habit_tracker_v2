# Cloud Deployment & Google OAuth Setup Guide

This guide covers deploying **Habit Tracker** with:

- **Supabase** (`ap-south-1`, Mumbai): Managed PostgreSQL database + Supabase Auth (Email + Password & Google OAuth)
- **Render**: FastAPI backend web service (`render.yaml`)
- **Vercel**: React + Vite SPA (`habit_tracker/frontend/vercel.json`)

---

## 1. Supabase Project Configuration

The production Supabase project (`habit-tracker`) details:

| Setting | Value |
|---|---|
| **Project URL** | `https://arilahsnamgczrrnwgey.supabase.co` |
| **JWKS URL** | `https://arilahsnamgczrrnwgey.supabase.co/auth/v1/.well-known/jwks.json` |
| **OAuth Callback URL** | `https://arilahsnamgczrrnwgey.supabase.co/auth/v1/callback` |
| **Database Region** | `ap-south-1` (Mumbai) |

### Auth Settings in Supabase Dashboard

1. **Email Provider** (`Authentication → Providers → Email`):
   - Ensure **Enable Email provider** is **ON**.
   - Toggle **Confirm email** **OFF** during initial launch so new users sign in immediately without hitting Supabase's built-in SMTP rate limit (can be re-enabled later with custom SMTP).
2. **URL Configuration** (`Authentication → URL Configuration`):
   - **Site URL**: `https://<your-app>.vercel.app` (use `http://localhost:5173` while testing locally before deploying Vercel).
   - **Redirect URLs** — add both the bare origins (matching `redirectTo: window.location.origin`) and the `/**` wildcard patterns:
     ```text
     http://localhost:5173
     http://localhost:5173/**
     http://127.0.0.1:5173
     http://127.0.0.1:5173/**
     https://<your-app>.vercel.app
     https://<your-app>.vercel.app/**
     ```
     *(Optional: add `https://<your-app>-*.vercel.app` and `https://<your-app>-*.vercel.app/**` if you want Vercel preview deployments to complete OAuth redirects.)*

---

## 2. Enabling "Continue with Google" (Google Cloud OAuth Setup)

The frontend **Continue with Google** button is already wired to Supabase Auth. Complete these one-time steps in Google Cloud Console and Supabase Dashboard to activate it:

### Step A — Google Cloud Console

1. Open [Google Cloud Console](https://console.cloud.google.com/) and select or create a project.
2. Go to **APIs & Services → OAuth consent screen** (or **Google Auth Platform → Branding / Audience**):
   - Choose **External** user type.
   - Fill in **App name** (e.g. `Habit Tracker`), **User support email**, and **Developer contact information**.
   - Under **Audience**, either publish the app to **In production** or add your own Google account under **Test users**.
3. Go to **APIs & Services → Credentials → + Create Credentials → OAuth client ID**:
   - **Application type**: `Web application`
   - **Name**: `Habit Tracker Supabase Auth`
   - **Authorized JavaScript origins** (add both):
     ```text
     http://localhost:5173
     https://<your-app>.vercel.app
     ```
   - **Authorized redirect URIs** (exact copy-paste):
     ```text
     https://arilahsnamgczrrnwgey.supabase.co/auth/v1/callback
     ```
4. Click **Create** and copy the generated **Client ID** and **Client Secret**.

### Step B — Supabase Dashboard

1. Open **Supabase Dashboard → Authentication → Providers → Google**.
2. Toggle **Enable Sign in with Google** to **ON**.
3. Paste the Google **Client ID** and **Client Secret** from Step A.
4. Click **Save**.

> **Security Note:** Never commit the Google Client Secret, Supabase `service_role` key, or PostgreSQL password to git or paste them into frontend `VITE_*` variables.

---

## 3. Deploying the Backend to Render

The repository root includes [`render.yaml`](../render.yaml) configured for the FastAPI service:

- **Root Directory**: `habit_tracker/backend`
- **Build Command**: `pip install -r ../requirements.txt`
- **Start Command**: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path**: `/openapi.json`

### Deploy Steps

1. In [Render Dashboard](https://dashboard.render.com/), choose **New + → Blueprint** (or **New + → Web Service**) and connect this GitHub repository.
2. When prompted for unsynced environment variables (`sync: false` in `render.yaml`), configure:

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | Supabase PostgreSQL **Session Pooler** URI (`postgresql://postgres.arilahsnamgczrrnwgey:<db-password>@aws-0-ap-south-1.pooler.supabase.com:5432/postgres`) from **Supabase Dashboard → Project Settings → Database → Connect** *(Session Pooler is recommended on Render for IPv4 compatibility)* |
   | `SUPABASE_URL` | `https://arilahsnamgczrrnwgey.supabase.co` |
   | `CORS_ORIGINS` | `https://<your-app>.vercel.app` *(exact origin, no trailing slash; comma-separate multiple origins if needed)* |

   The remaining backend variables have default `value:` entries in `render.yaml` and do not prompt on Blueprint import (override in Render Dashboard if needed):

   | Variable | Default in `render.yaml` |
   |---|---|
   | `APP_ENV` | `production` |
   | `APP_TIMEZONE` | `UTC` *(fallback timezone when callers omit the `X-Timezone` header; browsers send `X-Timezone` automatically)* |
   | `SUPABASE_JWT_AUDIENCE` | `authenticated` |

3. Deploy the service. Render runs `alembic upgrade head` automatically before starting `uvicorn`, ensuring all migrations and Row Level Security (RLS) rules are applied to Supabase PostgreSQL.
4. Copy your live Render URL (e.g. `https://habit-tracker-api.onrender.com`).

---

## 4. Deploying the Frontend to Vercel

SPA fallback routing is pre-configured in [`habit_tracker/frontend/vercel.json`](../habit_tracker/frontend/vercel.json) so direct links and page refreshes on nested routes (`/history/:date`, `/domains/:id`, `/login`) always resolve to `/index.html`.

### Deploy Steps

1. In [Vercel Dashboard](https://vercel.com/new), import this GitHub repository.
2. Set **Root Directory** to `habit_tracker/frontend`.
3. Confirm build settings:
   - **Framework Preset**: `Vite`
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
4. Add Environment Variables:

   | Variable | Value |
   |---|---|
   | `VITE_SUPABASE_URL` | `https://arilahsnamgczrrnwgey.supabase.co` |
   | `VITE_SUPABASE_PUBLISHABLE_KEY` | Your Supabase **Publishable Key** from **Supabase Dashboard → Project Settings → API** *(never use the `service_role` / secret key)* |
   | `VITE_API_BASE_URL` | Your Render backend URL (e.g. `https://habit-tracker-api.onrender.com`, no trailing slash) |

5. Click **Deploy**.
6. Once Vercel assigns your production URL (`https://<your-app>.vercel.app`):
   - Update `CORS_ORIGINS` on Render to include `https://<your-app>.vercel.app`.
   - Update **Site URL** and **Redirect URLs** in Supabase Dashboard (`Authentication → URL Configuration`).
   - Update **Authorized JavaScript origins** in Google Cloud Console if you enabled Google OAuth.

---

## 5. Security & Verification Checklist

- **Row Level Security (RLS)**: Enabled via Alembic migration on all six application tables (`users`, `domains`, `tasks`, `days`, `daily_logs`, `domain_results`) with no `anon` or `authenticated` PostgREST policies (deny-by-default on Supabase's public Data API). FastAPI connects directly via Postgres and enforces strict `user_id` scoping on every query.
- **Zero Secrets in Git or Frontend Bundle**:
  - `.gitignore` excludes `.env`, `.env.*` (except `!.env.example`), and `*.db`.
  - Only `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`, and `VITE_API_BASE_URL` are exposed to the browser.
- **End-to-End Smoke Test**:
  1. Open the deployed Vercel URL → sign up with Email + Password (or **Continue with Google**).
  2. Confirm `GET /auth/me` auto-provisions your `User` record and shows your email/display name in the navbar.
  3. Create a **Domain** and **Task**, log a **Daily Log**, grade the day, and refresh directly on `/history/<YYYY-MM-DD>` and `/domains/<id>` to verify zero 404s.
