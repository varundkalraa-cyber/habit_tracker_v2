# HabitTracker_v1 Glossary

Domain language, database models, exact variable/column names, business logic interfaces, schemas, and routes currently present in the `HabitTracker_v1` codebase.

---

## Domain Language

### Core Concepts

**User**:
An authenticated person who owns **Domains**, **Tasks**, **Daily Logs**, and **Domain Results**.
_Avoid_: Account, member, profile

**Domain**:
A habit category tracked per day (e.g., Coding, Fitness) that defines a daily **Minimum**, groups **Tasks**, and produces one daily **Domain Result**. Modeled by `Domain` (`domains` table). Distinguished as **Primary Domain** or **Secondary Domain** via `is_primary`, and soft-archived via `is_active` to preserve historical logs and streaks.
_Avoid_: Habit, category, area

**Primary Domain**:
A **Domain** with `is_primary=True`.

**Secondary Domain**:
A **Domain** with `is_primary=False`.
_Avoid_: Sub-domain, `Secondary` table (deprecated for v1)

**Archived Domain**:
A **Domain** soft-deactivated via `is_active=False` so it is excluded from active daily checklists and read-only for new logs/grading, while remaining visible in historical **Day** and **Domain Result** views and allowing its name to be reused by a new active **Domain**.
_Avoid_: Deleted domain, disabled habit

**Minimum**:
The required positive integer count of completed **Tasks** (`Domain.minimum >= 1`) needed to earn a **WIN** for a **Domain** on a normal day.

**Task**:
An actionable checklist item belonging to a **Domain** and a **User** (`Task` / `tasks` table). May be flagged as an **MVD Task** (`is_mvd`) and soft-deactivated via `is_active=False` — preserving historical **Daily Logs** and historical visibility on recorded dates while excluding inactive tasks from new grading.
_Avoid_: Habit item, action, todo

**Daily Log**:
A single day's completion record (`completed` boolean and optional `feedback`) for one **Task** and one **User** on a specific calendar `date` (`DailyLog` / `daily_logs` table). Saved incrementally as an in-progress draft during the day without prematurely grading the **Domain**.
_Avoid_: Check-in, entry

**Day**:
The canonical date-level record for a **User** on a specific calendar `date` (`Day` / `days` table, composite PK `(user_id, date)`). Stores date-level metadata (`notes`, `created_at`) only — does **not** hold global MVD state, so one user-day can contain multiple independent **Domain Results** without duplicating MVD state across models.

**Domain Result**:
The daily graded outcome (`WIN`, `LOSS`, or `MVD`) for one **Domain** and one **User** on a specific calendar `date` (`DomainResult` / `domain_results` table), along with the domain-specific **MVD Reason** (`mvd_reason`) whenever `status == 'MVD'`.
_Avoid_: Day score, grade, summary

### Daily Outcomes & Rules

**Status**:
The graded result string stored in `DomainResult.status` and returned by `compute_domain()`. Restricted to three canonical values: `'WIN'`, `'LOSS'`, or `'MVD'`.

**WIN**:
A **Domain Result** achieved in normal mode (`mvd_status=False`) when completed **Tasks** (`tasks_done`) meet or exceed the daily **Minimum**. The only **Status** that increments `current_streak`.

**LOSS** (also called **Miss** in streak/warning keys):
A failed **Domain Result** — either `tasks_done < minimum` in normal mode, or at least one incomplete **MVD Task** when `mvd_status=True`.

**MVD (Minimum Viable Day)**:
A reduced-effort fallback mode (`mvd_status=True`) where the **User** provides a mandatory **MVD Reason** and completes all **MVD Tasks** (`Task.is_mvd=True`) instead of meeting the normal **Minimum**. Succeeding yields status `'MVD'`; missing any **MVD Task** yields `'LOSS'`. Does not increment `current_streak`.

**MVD Reason**:
A mandatory non-empty explanation required whenever a **Domain** is graded as `'MVD'` on a date, stored on `DomainResult.mvd_reason` (since MVD is domain-specific and one user-day can have `WIN` in one domain and `MVD` in another). Enforced via a database check constraint and non-empty validation outside `compute_domain()`.

**Unlogged Day**:
Any calendar day missing from a **Domain**'s recorded history — either between logged dates or trailing after the latest logged date up to that **Domain**'s **Evaluation Cutoff**. Treated as `'LOSS'` during calendar-day **Streak** and **Warning** evaluation (so gaps break consecutive-day MVD runs and count toward the rolling **4-Day Window**).

**Evaluation Cutoff**:
The inclusive end date used when evaluating live **Streak** and **Warning** metrics for a single **Domain**: `today` if that **Domain** already has a **Domain Result** for `today`, otherwise `yesterday` (`today - 1`). Computed independently per **Domain** so grading one **Domain** today never penalizes another ungraded **Domain**.

**Weekly MVD Limit**:
Hard cap of **2 MVDs per calendar week** (Monday through Sunday), checked per **Domain** by `check_mvd_limit(data, today)`. A 3rd MVD in the same week is rejected (MVD mode cannot be activated; the day must be graded normally against **Minimum** as `WIN` or `LOSS`). Tracked independently from the **Consecutive MVD Rule**.

**Consecutive MVD Rule**:
Cross-week consecutive-calendar-day guardrail tracked independently of the **Weekly MVD Limit**: 1st MVD is allowed, 2nd consecutive calendar-day MVD pauses the streak and raises `consecutive_mvd_warning`, and 3rd consecutive calendar-day MVD resets the **Streak** (even across a week boundary, e.g., Sun -> Mon -> Tue).

**Streak**:
Consecutive **WIN** count (`current_streak`) computed independently per **Domain** from its calendar-dated `{"date": date, "status": str}` **Domain Result** history (with **Unlogged Days** treated as `'LOSS'`).
- **Increments**: Only `WIN` increments `current_streak` by 1.
- **Pauses**: Single `LOSS`, single `MVD`, 2 consecutive `MVD`s (with warning), and `LOSS + MVD` in a **4-Day Window** pause without resetting.
- **Resets (only 2 conditions)**: (1) `>= 2` `LOSS` outcomes within a rolling 4-calendar-day window, or (2) `3` consecutive calendar-day `MVD` outcomes (including across week boundaries).

**4-Day Window**:
A rolling 4-calendar-day lookback based on actual calendar dates (not just the last 4 non-empty records). Used to detect `>= 2` `LOSS` outcomes (`window_reset`). `LOSS` and `MVD` are never combined into a shared failure counter.

**Warning**:
Insight flags computed by `warn()` over calendar-dated **Domain** history: `window_reset` (reset condition met: `>= 2` `LOSS`es in a rolling 4-calendar-day window), `consecutive_mvd_warning` (2 consecutive calendar-day `MVD`s — warns without resetting), `weekly_misses`, and `weekly_mvd`.

---

## Database Models & Exact Field Names

All models inherit from `Base` (`habit_tracker/backend/app/database/base.py`) and are re-exported in `habit_tracker/backend/app/models/__init__.py`.

### `User` (`models/users.py`)
- **Table name**: `users`
- **Columns**:
  - `user_id: Mapped[int]` — primary key
  - `username: Mapped[str]` — `String(60)`, `nullable=False`, `unique=True`
  - `password_hash: Mapped[str]` — `String(100)`, `nullable=False`
  - `created_at: Mapped[datetime]` — `DateTime`, default `lambda: datetime.now(timezone.utc)`
- **Relationships**:
  - `domains: Mapped[list["Domain"]]` (`back_populates="user"`)
  - `secondary_domains: Mapped[list["Secondary"]]` (`back_populates="user"`)
- **Check constraints**:
  - `ck_username_not_empty`: `length(trim(username)) > 0`
  - `ck_password_hash_not_empty`: `length(trim(password_hash)) > 0`

### `Domain` (`models/domains.py`)
- **Table name**: `domains`
- **Columns**:
  - `domain_id: Mapped[int]` — primary key
  - `domain_name: Mapped[str]` — `String(100)`, `nullable=False`
  - `description: Mapped[str | None]` — `String(255)`, `nullable=True`
  - `is_primary: Mapped[bool]` — `Boolean`, `nullable=False`, `default=False`
  - `created_at: Mapped[datetime]` — `DateTime`, default `lambda: datetime.now(timezone.utc)`
  - `user_id: Mapped[int]` — `ForeignKey("users.user_id")`, `nullable=False`
- **Relationships**:
  - `user: Mapped["User"]` (`back_populates="domains"`)
  - `results: Mapped[list["DomainResult"]]` (`back_populates="domain"`)
  - `tasks: Mapped[list["Task"]]` (`back_populates="domain"`)

### `Task` (`models/tasks.py`)
- **Table name**: `tasks`
- **Columns**:
  - `task_id: Mapped[int]` — primary key, `index=True`
  - `description: Mapped[str]` — `String(255)`, `nullable=False`
  - `is_mvd: Mapped[bool]` — `Boolean`, `default=False`, `nullable=False`
  - `is_active: Mapped[bool]` — `Boolean`, `default=True`, `nullable=False`
  - `created_at: Mapped[datetime]` — `DateTime`, default `datetime.utcnow`
  - `domain_id: Mapped[int]` — `ForeignKey("domains.domain_id")`, `nullable=False`
  - `user_id: Mapped[int]` — `ForeignKey("users.user_id")`, `nullable=False`
- **Relationships**:
  - `daily_logs: Mapped[list["DailyLog"]]` (`back_populates="task"`)
  - `domain: Mapped["Domain"]` (`back_populates="tasks"`)
- **Check constraints**:
  - `description_not_blank`: `length(trim(description)) > 0`

### `DailyLog` (`models/daily_logs.py`)
- **Table name**: `daily_logs`
- **Composite primary key**: `(task_id, user_id, date)`
- **Columns**:
  - `task_id: Mapped[int]` — `ForeignKey("tasks.task_id")`, primary key, `nullable=False`
  - `user_id: Mapped[int]` — `ForeignKey("users.user_id")`, primary key, `nullable=False`
  - `date: Mapped[date]` — `Date`, primary key
  - `completed: Mapped[bool]` — `Boolean`, `nullable=False`
  - `feedback: Mapped[str | None]` — `String(200)`, `nullable=True`
- **Relationships**:
  - `task: Mapped["Task"]` (`back_populates="daily_logs"`)

### `DomainResult` (`models/domain_results.py`)
- **Table name**: `domain_results`
- **Composite primary key**: `(domain_id, user_id, date)`
- **Columns**:
  - `domain_id: Mapped[int]` — `ForeignKey("domains.domain_id")`, primary key, `nullable=False`
  - `user_id: Mapped[int]` — `ForeignKey("users.user_id")`, primary key, `nullable=False`
  - `date: Mapped[date]` — `Date`, primary key, `nullable=False`
  - `status: Mapped[str]` — `String(30)`, `nullable=False`
- **Relationships**:
  - `domain: Mapped["Domain"]` (`back_populates="results"`)
- **Check constraints**:
  - `valid_domain_result_status`: `status IN ('WIN', 'LOSS', 'MVD')`

### `Secondary` (`models/secondary.py`)
- **Table name**: `secondary_domains`
- **Columns**:
  - `domain_id: Mapped[int]` — primary key
  - `domain_name: Mapped[str]` — `String(100)`, `nullable=False`
  - `description: Mapped[str | None]` — nullable string (no explicit `String(...)` length)
  - `created_at: Mapped[datetime]` — `DateTime`, default `lambda: datetime.now(timezone.utc)`
  - `user_id: Mapped[int]` — `ForeignKey("users.user_id")`, `nullable=False`
- **Relationships**:
  - `user: Mapped["User"]` (`back_populates="secondary_domains"`)
  - `tasks: Mapped[list["SecondaryTask"]]` (`back_populates="domain"`)

### `SecondaryTask` (`models/secondary_tasks.py`)
- **Table name**: `secondary_task` *(singular)*
- **Columns**:
  - `task_id: Mapped[int]` — primary key
  - `domain_id: Mapped[int]` — `ForeignKey("secondary_domains.domain_id")`, `nullable=False`
  - `user_id: Mapped[int]` — `ForeignKey("users.user_id")`, `nullable=False`
  - `description: Mapped[str | None]` — `String(255)`, `nullable=True`
  - `is_active: Mapped[bool]` — `Boolean`, `nullable=False`, `default=True`
  - `created_at: Mapped[datetime]` — `DateTime`, default `lambda: datetime.now(timezone.utc)`
- **Relationships**:
  - `domain: Mapped["Secondary"]` (`back_populates="tasks"`)

---

## Business Logic Functions & Variable Names

All business logic lives in `habit_tracker/backend/app/logic/`.

### `logic/compute_day_result.py`
- **Function**: `compute_domain(tasks: list[dict], minimum: int, mvd_tasks: list[dict], mvd_status: bool) -> str`
- **Input dict key**: `'done'` (`bool`) on every item in `tasks` and `mvd_tasks`
- **Local variables**: `tasks_done`
- **Return values**: `'WIN'`, `'LOSS'`, `'MVD'`
- **Exception**: `ValueError("MVD mode enabled but no MVD tasks provided")`

### `logic/compute_streak.py`
- **Function**: `streak(hist)` -> `dict`
- **Parameters**: `hist` (list of `'WIN' | 'LOSS' | 'MVD'` ordered oldest-to-newest)
- **Local variables**: `current_streak`, `reset_point`, `day`, `window_start`, `window`, `non_wins_in_window`
- **Return dict keys**:
  - `"current_streak"` (`int`)
  - `"misses"` (`int`) — total `"LOSS"` count across `hist`
  - `"misses_in_week"` (`int`) — `"LOSS"` count in `hist[-7:]`
  - `"mvd_in_week"` (`int`) — `"MVD"` count in `hist[-7:]`
- **Exception**: `ValueError(f"Invalid value '{day}'. Expected WIN, LOSS, or MVD.")`

### `logic/mvd.py`
- **Function**: `check_mvd_limit(data)` -> `int`
- **Parameters**: `data` (list of status strings ordered oldest-to-newest)
- **Local variables**: `today` (`date.today().weekday()`), `week` (`data[-(today + 1):]`), `used_mvd`
- **Return value**: remaining weekly MVDs (`0`, `1`, or `2`)

### `logic/warning.py`
- **Function**: `warn(hist: list)` -> `dict`
- **Parameters**: `hist`
- **Local variables**: `recent_misses`, `window_reset`, `weekly_misses`, `recent_mvd`, `window_reset_mvd`, `weekly_mvd`
- **Return dict keys**:
  - `'weekly_misses'` (`int`) — `"LOSS"` count in `hist[-7:]`
  - `'window_reset'` (`bool`) — `recent_misses >= 2` in `hist[-4:]`
  - `'weekly_mvd'` (`int`) — `"MVD"` count in `hist[-7:]`
  - `'window_reset_mvd'` (`bool`) — `recent_mvd >= 2` in `hist[-4:]`
- **Exception**: `ValueError("There is no data to load insights")`

---

## Pydantic Schemas

Located in `habit_tracker/backend/app/schemas/`.

### `schemas/users_schemas.py`
- **`UserRegister(BaseModel)`**:
  - `username: str`
  - `password: str`
- **`UserResponse(BaseModel)`**:
  - `user_id: int`
  - `username: str`
  - `Config.from_attributes = True`

---

## Routes & API Endpoints

**None implemented yet.**

- `habit_tracker/backend/app/routes/auth.py` exists as an empty file (0 bytes).
- No FastAPI application instance (`main.py`), dependency injection (`get_db`), or routers for auth, domains, tasks, daily logs, domain results, streaks, warnings, or secondary domains have been created yet.

---

## Database Infrastructure & Utility Scripts

- **`database/base.py`**: `Base` (`DeclarativeBase`)
- **`database/db.py`**:
  - `BASE_DIR` (`Path(__file__).resolve().parents[2]` -> `habit_tracker/backend/`)
  - `DATABASE_URL` (`sqlite:///<BASE_DIR>/habit_tracker.db`)
  - `engine` (SQLite engine with `check_same_thread=False`)
  - `enable_sqlite_foreign_keys(dbapi_connection, connection_record)` (sets `PRAGMA foreign_keys=ON` on connect)
  - `SessionLocal` (`sessionmaker(autocommit=False, autoflush=False, bind=engine)`)
- **`create_db.py`**: Runs `Base.metadata.create_all(bind=engine)` after importing `models`.
- **`seed.py`**: `seed_users()` inserts 5 sample `User` rows (`varun`, `kishan`, `rahul`, `arjun`, `neha` with `fake_hash_001`–`fake_hash_005`).
- **`trying_db.py`**: Scratch script defining `create_test_user(session)` (`username="domain_test_user"`, `password_hash="fake_hash"`).

---

## Existing Naming Inconsistencies to Be Aware Of

| Concept | Variant A | Variant B | Where They Appear |
| :--- | :--- | :--- | :--- |
| Secondary task table | `secondary_task` (singular) | `tasks`, `secondary_domains`, `daily_logs`, `domain_results` (plural) | `models/secondary_tasks.py` vs. all other models |
| Secondary domain model name | `Secondary` | `SecondaryTask` / `secondary_domains` | `models/secondary.py` vs. `models/secondary_tasks.py` |
| Task completion flag | `completed` | `'done'` | `DailyLog.completed` vs. `compute_domain()` dict key |
| Status history parameter | `hist` | `data` | `streak(hist)`, `warn(hist)` vs. `check_mvd_limit(data)` |
| Weekly loss/MVD keys | `misses_in_week`, `mvd_in_week` | `weekly_misses`, `weekly_mvd` | `streak()` return dict vs. `warn()` return dict |
| UTC timestamp default | `lambda: datetime.now(timezone.utc)` | `datetime.utcnow` | `User`/`Domain`/`Secondary`/`SecondaryTask` vs. `Task` |
| Import root | `database.*` / `models.*` | `app.database.*` / `app.models.*` | Models, tests, `create_db.py`, `trying_db.py` vs. `seed.py` |
