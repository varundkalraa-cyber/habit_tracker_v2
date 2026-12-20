# HabitTracker_v1 — Current State

Snapshot of what is implemented and verified, what is half-finished or missing, and the current repository structure.

**Git baseline**: `580b3b2` on `main` (most recent milestone tag: `v0.1-backend-tested` at `bf0385b`).

---

## Executive Summary

`HabitTracker_v1` is currently a **backend-only foundation** in Python consisting of:
- A complete SQLAlchemy 2.0 + SQLite data model (7 tables) with foreign-key enforcement and check constraints.
- Four pure-Python domain logic modules covering daily grading, streak calculation, weekly MVD limits, and warning flags.
- A 12-file pytest suite with **94 test functions** covering unit logic, database constraints/relationships, and end-to-end model+logic workflows.

The **FastAPI HTTP layer, authentication endpoints, service/orchestration layer, and frontend have not been built yet** — work paused right at the start of `auth.py` (with `UserRegister`/`UserResponse` Pydantic schemas created and `routes/auth.py` left as an empty placeholder).

---

## What Is Already Working

### 1. Database Engine & Schema (`habit_tracker/backend/app/database/`, `models/`)
- **SQLite connection & FK enforcement** (`database/db.py`): Configures `engine`, `SessionLocal`, and a SQLAlchemy `connect` event hook (`enable_sqlite_foreign_keys`) that executes `PRAGMA foreign_keys=ON` on every connection.
- **Declarative base & table creation** (`database/base.py`, `create_db.py`): Creates `habit_tracker/backend/habit_tracker.db` via `Base.metadata.create_all(bind=engine)`.
- **7 SQLAlchemy ORM models** (`models/__init__.py`):
  - `User` (`users`): unique non-blank `username`, non-blank `password_hash`, `created_at`, relationships to `Domain` and `Secondary`.
  - `Domain` (`domains`): `domain_name`, nullable `description`, `is_primary` flag, `user_id` FK, relationships to `User`, `Task`, and `DomainResult`.
  - `Task` (`tasks`): non-blank `description`, `is_mvd`, `is_active`, `domain_id` & `user_id` FKs, relationships to `Domain` and `DailyLog`.
  - `DailyLog` (`daily_logs`): composite PK `(task_id, user_id, date)`, `completed` boolean, nullable `feedback`, relationship to `Task`.
  - `DomainResult` (`domain_results`): composite PK `(domain_id, user_id, date)`, `status` constrained to `('WIN', 'LOSS', 'MVD')`, relationship to `Domain`.
  - `Secondary` (`secondary_domains`) & `SecondaryTask` (`secondary_task`): secondary domain and task tables linked to `User` and to each other.

### 2. Core Business Logic (`habit_tracker/backend/app/logic/`)
- **Daily domain grading** (`compute_day_result.py` -> `compute_domain()`):
  - Normal mode (`mvd_status=False`): returns `'WIN'` if completed tasks `>= minimum`, else `'LOSS'`.
  - MVD mode (`mvd_status=True`): raises `ValueError` if `mvd_tasks` is empty; returns `'LOSS'` if any MVD task has `done=False`, else `'MVD'`.
- **Streak calculation** (`compute_streak.py` -> `streak()`):
  - Processes per-domain status history (`"WIN"`, `"LOSS"`, `"MVD"`), raising `ValueError` on invalid values.
  - Resets `current_streak` to `0` and advances `reset_point` whenever `>= 2` non-WINs (`LOSS` or `MVD`) appear in a 4-day sliding window.
  - Returns `current_streak`, total `misses`, `misses_in_week`, and `mvd_in_week`.
- **Weekly MVD allowance** (`mvd.py` -> `check_mvd_limit()`):
  - Slices the current calendar week (Monday through today via `date.today().weekday()`) and returns remaining MVDs (`0`, `1`, or `2`) out of a hard weekly limit of 2.
- **Warning insights** (`warning.py` -> `warn()`):
  - Raises `ValueError` on empty history.
  - Returns `weekly_misses`, `weekly_mvd`, `window_reset` (`>= 2` `LOSS` in last 4 days), and `window_reset_mvd` (`>= 2` `MVD` in last 4 days).

### 3. Automated Test Suite (`habit_tracker/backend/tests/` — 94 tests across 12 files)
- **Logic unit tests (34 tests)**:
  - `test_compute_day_result.py` (11), `test_compute_streak.py` (10), `test_mvd.py` (4), `test_warning.py` (9).
- **ORM / constraint / relationship tests (45 tests)**:
  - `test_domains.py` (6), `test_tasks.py` (7), `test_daily_logs.py` (10), `test_domain_results.py` (13), `test_secondary.py` (5), `test_secondary_relationships.py` (4).
- **Workflow & integration tests (15 tests)**:
  - `test_workflow.py` (5): exercises `User -> Domain -> Task -> DailyLog -> compute_domain() -> DomainResult`.
  - `test_full_integration.py` (10): exercises full DB persistence through `compute_domain()`, `streak()`, `warn()`, and `check_mvd_limit()`.

---

## What Is Half-Finished, Missing, or Inconsistent

### 1. API & Auth Layer (Just Started)
- `schemas/users_schemas.py` exists with `UserRegister` and `UserResponse`, but uses Pydantic v1-style `class Config: from_attributes = True` even though `requirements.txt` pins `pydantic==2.13.4` (should migrate to `model_config = ConfigDict(from_attributes=True)`).
- `routes/auth.py` is an **empty file** (0 bytes) — no registration, login, password hashing, or token/session handling exists yet.
- **No FastAPI app entry point** (`main.py`), no DB session dependency (`get_db`), and **no CRUD/analytics routes** or schemas for domains, tasks, daily logs, domain results, streaks, warnings, or secondary domains.

### 2. Missing Service / Glue Layer
- Pure logic functions expect plain Python structures (`[{"done": True}]`, `["WIN", "LOSS", "MVD"]`) rather than ORM objects.
- Currently, converting SQLAlchemy `DailyLog`/`Task`/`DomainResult` rows into logic inputs and persisting results only happens manually inside `test_workflow.py` and `test_full_integration.py`. No application service module exists yet.

### 3. Domain Model & Logic Gaps
- **No `minimum` column on `Domain`**: `compute_domain()` requires `minimum: int`, but `Domain` does not store a per-domain daily task minimum yet.
- **Primary vs. Secondary domain modeling overlap**: `Domain` has an `is_primary: bool` column (`default=False`), yet a separate `Secondary` (`secondary_domains`) table also exists.
- **Secondary domains have no tracking loop**: `Secondary` and `SecondaryTask` have no daily log table, no grading/streak logic, and no constraint tests on `SecondaryTask` columns.
- **Unimplemented MVD rules documented in comments (`logic/mvd.py`)**:
  - `reason` parameter (anti-excuse requirement) is not implemented.
  - "2 MVDs in a row warning / 3rd becomes streak breaker" is not implemented in `mvd.py`.
  - `["MVD", "LOSS", "MVD"]` decay-pattern warning ("next 3 days should be wins") is not implemented.
- **Rule divergence between `streak()` and `warn()`**:
  - `streak()` resets when `LOSS` + `MVD` **combined** reach `>= 2` in 4 days.
  - `warn()` counts `LOSS` (`window_reset`) and `MVD` (`window_reset_mvd`) **separately**, so a mixed `["LOSS", "MVD", "WIN", "WIN"]` triggers a streak reset in `streak()` without raising either 4-day warning flag in `warn()`.
- **Calendar-day flakiness in `check_mvd_limit()` integration tests**:
  - `check_mvd_limit()` uses live `date.today().weekday()` to slice `data[-(today + 1):]`.
  - While `test_mvd.py` mocks `logic.mvd.date`, `test_full_integration.py` calls `check_mvd_limit()` **without mocking `date`** — so tests asserting `remaining == 0` or `1` over a 7-day history can fail early in the week (e.g., Monday–Wednesday).

### 4. Packaging, Imports, & Test Hygiene Issues
- **Missing dependencies in `habit_tracker/requirements.txt`**: `sqlalchemy` is not listed (even though every DB/model/test file imports it), and no password-hashing or auth library (`passlib`, `bcrypt`, `argon2-cffi`, `pyjwt`, etc.) is listed yet.
- **Broken import path in `seed.py`**: `seed.py` imports `from app.database.db import ...` and `from app.models.users import User`, whereas `models/users.py` imports `from database.base import Base` (matching `pytest.ini`'s `pythonpath = app`). Running `seed.py` without matching `PYTHONPATH` fails.
- **Deprecated timestamp default in `Task`**: `models/tasks.py` uses `default=datetime.utcnow`, whereas all other models use `default=lambda: datetime.now(timezone.utc)`.
- **Tests write to the real SQLite file**: ORM tests import `SessionLocal` and `engine` directly from `database.db`, writing test rows to `habit_tracker/backend/habit_tracker.db` rather than an isolated/in-memory test database.
- **Partial `DailyLog` constraint tests**: Several negative tests in `test_daily_logs.py` (`test_null_date`, `test_null_completed`, `test_invalid_task_id`, `test_duplicate_daily_log`) omit `user_id` when constructing `DailyLog`, meaning SQLite fails on `NOT NULL user_id` before necessarily exercising the specific constraint named by the test.
- **Leftover scratch / doc artifacts**: `app/trying_db.py` is an ad-hoc manual script, and `README.md` has a garbled UTF-16 string on line 2.

### 5. Not Yet Started (Per `future_plans.md`)
- Frontend UI (Streamlit or web client).
- Database migrations (Alembic) and cloud Postgres migration (planned as Phase 6).
- Any mobile/notification/social features (explicitly deferred in `future_plans.md`).

---

## Current Folder Structure

```text
HabitTracker_v1/
├── .agents/                          # Local AI agent skills configuration
├── .gitignore                        # Ignores venv dirs, __pycache__, .pytest_cache, IDE dirs, *.db
├── README.md                         # Stub title (contains garbled line 2)
├── future_plans.md                   # Scope-creep guardrail & roadmap notes
├── docs/                             # Project documentation (GLOSSARY.md, current-state.md)
│   ├── GLOSSARY.md
│   └── current-state.md
└── habit_tracker/
    ├── __init__.py
    ├── requirements.txt              # FastAPI, Uvicorn, Pydantic v2, Pytest (missing SQLAlchemy)
    └── backend/
        ├── __init__.py
        ├── pytest.ini                # Sets pythonpath = app
        ├── app/
        │   ├── __init__.py
        │   ├── create_db.py          # Creates all SQLite tables via Base.metadata.create_all
        │   ├── seed.py               # Sample user seeder (import-path mismatch with models)
        │   ├── trying_db.py          # Ad-hoc manual DB test script
        │   ├── database/
        │   │   ├── __init__.py
        │   │   ├── base.py           # SQLAlchemy DeclarativeBase (Base)
        │   │   └── db.py             # SQLite engine, PRAGMA foreign_keys=ON, SessionLocal
        │   ├── logic/
        │   │   ├── __init__.py
        │   │   ├── compute_day_result.py   # compute_domain()
        │   │   ├── compute_streak.py       # streak()
        │   │   ├── mvd.py                  # check_mvd_limit()
        │   │   └── warning.py              # warn()
        │   ├── models/
        │   │   ├── __init__.py       # Exports all 7 ORM models
        │   │   ├── daily_logs.py     # DailyLog (daily_logs)
        │   │   ├── domain_results.py # DomainResult (domain_results)
        │   │   ├── domains.py        # Domain (domains)
        │   │   ├── secondary.py      # Secondary (secondary_domains)
        │   │   ├── secondary_tasks.py # SecondaryTask (secondary_task)
        │   │   ├── tasks.py          # Task (tasks)
        │   │   └── users.py          # User (users)
        │   ├── routes/
        │   │   ├── __init__.py
        │   │   └── auth.py           # Empty placeholder (0 bytes)
        │   └── schemas/
        │       ├── __init__.py
        │       └── users_schemas.py  # UserRegister, UserResponse
        └── tests/
            ├── __init__.py
            ├── test_compute_day_result.py
            ├── test_compute_streak.py
            ├── test_daily_logs.py
            ├── test_domain_results.py
            ├── test_domains.py
            ├── test_full_integration.py
            ├── test_mvd.py
            ├── test_secondary.py
            ├── test_secondary_relationships.py
            ├── test_tasks.py
            ├── test_warning.py
            └── test_workflow.py
```
