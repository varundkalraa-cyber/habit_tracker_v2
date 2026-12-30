# Stateless JWT Auth, Alembic Migrations, Soft-Archiving, and Centralized Date Provider

We authenticate API requests with stateless `HS256` JWT Bearer tokens (`PyJWT`) and `Argon2id` password hashing (`pwdlib[argon2]`), evolve the SQLite/Postgres schema exclusively via Alembic migrations preserving existing data, preserve historical records via soft-archiving (`is_active`) backed by partial unique indexes, and resolve "today" through a single centralized timezone-aware date provider.

- **Database migrations (Alembic)**: Schema changes (such as adding `Domain.is_active`, check constraints, and partial unique indexes) are managed via Alembic with `render_as_batch=True` for SQLite compatibility, ensuring existing rows in `users`, `domains`, `tasks`, `days`, `daily_logs`, and `domain_results` are preserved across upgrades without dropping tables.
- **Stateless JWT auth**:
  - `POST /auth/register`, `POST /auth/login` (`OAuth2PasswordRequestForm`, requiring `python-multipart`), and `GET /auth/me`.
  - Passwords are hashed with `Argon2id` (`pwdlib[argon2]`).
  - Access tokens are signed with `HS256` (`PyJWT`, 7-day expiry) and explicitly verified for `exp` (`require=["exp", "sub"]`) and `algorithms=["HS256"]`.
  - `JWT_SECRET_KEY` is environment-configured; `APP_ENV=production` fails fast on startup if missing or shorter than 32 bytes.
  - Identity uniqueness is normalized (`lower(trim(...))`) with DB-level unique-index protection (currently keyed on `User.username`; adding a normalized `email` column is tracked explicitly before Slice 2 implementation if desired).
  - Every resource query scopes strictly to `current_user.user_id`, returning `404 Not Found` for nonexistent or foreign-owned IDs.
- **Soft-archiving & historical visibility**: `Domain` gains `is_active: bool = True` (matching `Task.is_active`), trimmed non-blank `domain_name`, and a DB partial unique index on `(user_id, lower(domain_name)) WHERE is_active = 1` (SQLite) / `WHERE is_active = true` (Postgres) so archived names can be reused while preventing active duplicates. Archived domains are read-only for writes/grading (`409 Conflict`) and inactive recurring tasks (plus past one-off tasks after `active_from`) are excluded from default active task lists and new grading, while remaining visible in historical `GET /days/{date}`, `GET /domains/{id}/results`, `GET /domains/{id}/analytics`, and `?include_archived=true` list queries.
- **Centralized timezone-aware date provider**: `app/config.py` defines `APP_TIMEZONE` (default `"UTC"`, overridable e.g. `"Asia/Kolkata"`) and a centralized `get_today(settings=None, timezone_name=None)` using `zoneinfo.ZoneInfo`. Per-request HTTP callers may send an `X-Timezone` IANA timezone header, resolved via `get_request_today` in `app/dependencies.py` against the server's clock (falling back to `APP_TIMEZONE` when omitted/blank, and returning `422 INVALID_TIMEZONE` for invalid timezone names). All date-sensitive services accept an injectable `today: date | None = None`, all date-sensitive write and read routes inject `request_today`, and read/analytics endpoints accept an optional `as_of: date | None = None` override.
- **Standardized error contract**: All business errors return `{"code": "<MACHINE_CODE>", "detail": "<message>"}` with strict status separation: `401` (auth/token), `404` (missing or foreign-owned resource), `409` (state/uniqueness/concurrency conflict), and `422` (invalid input or grading rule violation).

## Considered Options

- **Recreating SQLite tables with `Base.metadata.create_all()`**: Rejected for schema evolution because `create_all()` cannot add columns, check constraints, or indexes to existing tables without data loss.
- **Server-side session cookies**: Rejected because stateless Bearer tokens work uniformly across Swagger UI, Streamlit, web SPAs, and future mobile clients without server session storage.
- **Hard-deleting `Domain`/`Task` with `ON DELETE CASCADE`**: Rejected because deleting a habit category or task would silently destroy historical `DailyLog`s, `DomainResult`s, and streak records.
- **Implicit server-local `date.today()`**: Rejected because cloud deployments run in UTC while personal usage may be in a different timezone (e.g., IST), causing midnight date drift.
