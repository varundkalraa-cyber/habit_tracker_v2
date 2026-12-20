from contextlib import contextmanager
import io
from pathlib import Path

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.exc import IntegrityError

from app.database.db import enable_sqlite_foreign_keys

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _make_alembic_config(db_url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", db_url)
    return config


@contextmanager
def _sqlite_engine(db_url: str):
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    event.listen(engine, "connect", enable_sqlite_foreign_keys)
    try:
        yield engine
    finally:
        engine.dispose()


def test_upgrade_0001_to_head_preserves_all_data_and_enforces_constraints(tmp_path):
    db_path = tmp_path / "migration_preserve.db"
    db_url = f"sqlite:///{db_path}"
    alembic_cfg = _make_alembic_config(db_url)

    command.upgrade(alembic_cfg, "0001")

    with _sqlite_engine(db_url) as engine:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert {
            "users",
            "domains",
            "days",
            "tasks",
            "daily_logs",
            "domain_results",
        }.issubset(tables)
        domain_cols_v1 = {c["name"] for c in inspector.get_columns("domains")}
        assert "is_active" not in domain_cols_v1

        now = "2026-03-01 10:00:00"
        d = "2026-03-01"
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users (user_id, username, password_hash, created_at) "
                    "VALUES (1, 'alice', 'hash_a', :now), (2, 'bob', 'hash_b', :now)"
                ),
                {"now": now},
            )
            conn.execute(
                text(
                    "INSERT INTO domains (domain_id, domain_name, description, is_primary, minimum, created_at, user_id) "
                    "VALUES (1, 'Coding', 'Daily coding', 1, 2, :now, 1), "
                    "(2, 'Fitness', NULL, 0, 1, :now, 2)"
                ),
                {"now": now},
            )
            conn.execute(
                text(
                    "INSERT INTO days (user_id, date, notes, created_at) "
                    "VALUES (1, :d, 'Great start', :now)"
                ),
                {"d": d, "now": now},
            )
            conn.execute(
                text(
                    "INSERT INTO tasks (task_id, description, is_mvd, is_active, created_at, domain_id, user_id) "
                    "VALUES (1, 'Solve 2 problems', 1, 1, :now, 1, 1)"
                ),
                {"now": now},
            )
            conn.execute(
                text(
                    "INSERT INTO daily_logs (task_id, user_id, date, completed, feedback) "
                    "VALUES (1, 1, :d, 1, 'Done')"
                ),
                {"d": d},
            )
            conn.execute(
                text(
                    "INSERT INTO domain_results (domain_id, user_id, date, status, mvd_reason) "
                    "VALUES (1, 1, :d, 'WIN', NULL)"
                ),
                {"d": d},
            )

    command.upgrade(alembic_cfg, "head")

    with _sqlite_engine(db_url) as engine:
        with engine.connect() as conn:
            users = conn.execute(text("SELECT user_id, username FROM users ORDER BY user_id")).fetchall()
            domains = conn.execute(
                text("SELECT domain_id, domain_name, is_active, minimum, user_id FROM domains ORDER BY domain_id")
            ).fetchall()
            days = conn.execute(text("SELECT user_id, date, notes FROM days")).fetchall()
            tasks = conn.execute(text("SELECT task_id, description, is_mvd, is_active FROM tasks")).fetchall()
            logs = conn.execute(text("SELECT task_id, user_id, date, completed, feedback FROM daily_logs")).fetchall()
            results = conn.execute(
                text("SELECT domain_id, user_id, date, status, mvd_reason FROM domain_results")
            ).fetchall()

        assert users == [(1, "alice"), (2, "bob")]
        assert domains == [(1, "Coding", 1, 2, 1), (2, "Fitness", 1, 1, 2)]
        assert days == [(1, "2026-03-01", "Great start")]
        assert tasks == [(1, "Solve 2 problems", 1, 1)]
        assert logs == [(1, 1, "2026-03-01", 1, "Done")]
        assert results == [(1, 1, "2026-03-01", "WIN", None)]

        # password_hash widened to VARCHAR(255) and uq_users_username_lower enforced
        user_cols = {c["name"]: c for c in inspect(engine).get_columns("users")}
        assert user_cols["password_hash"]["type"].length == 255
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO users (username, password_hash, created_at) "
                        "VALUES ('ALICE', 'hash_upper', :now)"
                    ),
                    {"now": now},
                )
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO users (username, password_hash, created_at) "
                        "VALUES (' Alice ', 'hash_padded', :now)"
                    ),
                    {"now": now},
                )

        # Blank domain_name rejected by ck_domain_name_not_empty
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO domains (domain_name, is_primary, is_active, minimum, created_at, user_id) "
                        "VALUES ('   ', 0, 1, 1, :now, 1)"
                    ),
                    {"now": now},
                )

        # Case-insensitive active duplicate for same user rejected by uq_active_domain_name_per_user
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO domains (domain_name, is_primary, is_active, minimum, created_at, user_id) "
                        "VALUES ('coding', 0, 1, 1, :now, 1)"
                    ),
                    {"now": now},
                )

        # Archiving existing domain allows reusing its name for a new active domain
        with engine.begin() as conn:
            conn.execute(text("UPDATE domains SET is_active = 0 WHERE domain_id = 1"))
            conn.execute(
                text(
                    "INSERT INTO domains (domain_name, is_primary, is_active, minimum, created_at, user_id) "
                    "VALUES ('coding', 1, 1, 3, :now, 1)"
                ),
                {"now": now},
            )
            # Another user can also use the same active domain name
            conn.execute(
                text(
                    "INSERT INTO domains (domain_name, is_primary, is_active, minimum, created_at, user_id) "
                    "VALUES ('Coding', 0, 1, 1, :now, 2)"
                ),
                {"now": now},
            )


def test_downgrade_and_reupgrade_cleanly(tmp_path):
    db_path = tmp_path / "migration_roundtrip.db"
    db_url = f"sqlite:///{db_path}"
    alembic_cfg = _make_alembic_config(db_url)

    command.upgrade(alembic_cfg, "head")

    now = "2026-03-01 10:00:00"
    with _sqlite_engine(db_url) as engine:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users (user_id, username, password_hash, created_at) "
                    "VALUES (1, 'carol', 'hash_c', :now)"
                ),
                {"now": now},
            )
            conn.execute(
                text(
                    "INSERT INTO domains (domain_id, domain_name, is_primary, is_active, minimum, created_at, user_id) "
                    "VALUES (1, 'Reading', 0, 1, 1, :now, 1)"
                ),
                {"now": now},
            )

    command.downgrade(alembic_cfg, "0002")

    with _sqlite_engine(db_url) as engine:
        inspector = inspect(engine)
        user_cols = {c["name"]: c for c in inspector.get_columns("users")}
        assert user_cols["password_hash"]["type"].length == 100
        user_index_names = {idx["name"] for idx in inspector.get_indexes("users")}
        assert "uq_users_username_lower" not in user_index_names
        with engine.connect() as conn:
            user_row = conn.execute(text("SELECT user_id, username FROM users")).fetchone()
        assert user_row == (1, "carol")

    command.downgrade(alembic_cfg, "0001")

    with _sqlite_engine(db_url) as engine:
        domain_cols = {c["name"] for c in inspect(engine).get_columns("domains")}
        assert "is_active" not in domain_cols
        with engine.connect() as conn:
            row = conn.execute(text("SELECT domain_id, domain_name FROM domains")).fetchone()
        assert row == (1, "Reading")

    command.upgrade(alembic_cfg, "head")

    with _sqlite_engine(db_url) as engine:
        user_cols = {c["name"]: c for c in inspect(engine).get_columns("users")}
        assert user_cols["password_hash"]["type"].length == 255
        with engine.connect() as conn:
            version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            user_row = conn.execute(text("SELECT user_id, username FROM users")).fetchone()
            row = conn.execute(text("SELECT domain_id, domain_name, is_active FROM domains")).fetchone()
        assert version == "0005"
        assert user_row == (1, "carol")
        assert row == (1, "Reading", 1)


def test_unstamped_pre_slice1_db_stamps_and_upgrades_cleanly(tmp_path):
    db_path = tmp_path / "unstamped_pre_slice1.db"
    db_url = f"sqlite:///{db_path}"
    alembic_cfg = _make_alembic_config(db_url)
    now = "2026-03-01 10:00:00"

    with _sqlite_engine(db_url) as engine:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE TABLE users ("
                    "  user_id INTEGER NOT NULL PRIMARY KEY, "
                    "  username VARCHAR(60) NOT NULL UNIQUE, "
                    "  password_hash VARCHAR(100) NOT NULL, "
                    "  created_at DATETIME NOT NULL, "
                    "  CONSTRAINT ck_username_not_empty CHECK (length(trim(username)) > 0), "
                    "  CONSTRAINT ck_password_hash_not_empty CHECK (length(trim(password_hash)) > 0)"
                    ")"
                )
            )
            conn.execute(
                text(
                    "CREATE TABLE domains ("
                    "  domain_id INTEGER NOT NULL PRIMARY KEY, "
                    "  domain_name VARCHAR(100) NOT NULL, "
                    "  description VARCHAR(255), "
                    "  is_primary BOOLEAN NOT NULL, "
                    "  minimum INTEGER NOT NULL, "
                    "  created_at DATETIME NOT NULL, "
                    "  user_id INTEGER NOT NULL REFERENCES users (user_id), "
                    "  CONSTRAINT ck_domain_minimum_positive CHECK (minimum >= 1)"
                    ")"
                )
            )
            conn.execute(
                text(
                    "CREATE TABLE tasks ("
                    "  task_id INTEGER NOT NULL PRIMARY KEY, "
                    "  description VARCHAR(255) NOT NULL, "
                    "  is_mvd BOOLEAN NOT NULL, "
                    "  is_active BOOLEAN NOT NULL, "
                    "  created_at DATETIME NOT NULL, "
                    "  domain_id INTEGER NOT NULL REFERENCES domains (domain_id), "
                    "  user_id INTEGER NOT NULL REFERENCES users (user_id), "
                    "  CONSTRAINT description_not_blank CHECK (length(trim(description)) > 0)"
                    ")"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO users (user_id, username, password_hash, created_at) "
                    "VALUES (1, 'alice', 'hash_a', :now), (2, 'bob', 'hash_b', :now)"
                ),
                {"now": now},
            )
            conn.execute(
                text(
                    "INSERT INTO domains (domain_id, domain_name, description, is_primary, minimum, created_at, user_id) "
                    "VALUES (1, 'Coding', 'Daily coding', 1, 2, :now, 1), "
                    "(2, 'Fitness', NULL, 0, 1, :now, 2)"
                ),
                {"now": now},
            )

        inspector = inspect(engine)
        assert "alembic_version" not in inspector.get_table_names()
        assert "is_active" not in {c["name"] for c in inspector.get_columns("domains")}

    command.stamp(alembic_cfg, "0001")
    command.upgrade(alembic_cfg, "head")

    with _sqlite_engine(db_url) as engine:
        with engine.connect() as conn:
            version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            users = conn.execute(text("SELECT user_id, username FROM users ORDER BY user_id")).fetchall()
            domains = conn.execute(
                text("SELECT domain_id, domain_name, is_active, minimum, user_id FROM domains ORDER BY domain_id")
            ).fetchall()

        assert version == "0005"
        assert users == [(1, "alice"), (2, "bob")]
        assert domains == [(1, "Coding", 1, 2, 1), (2, "Fitness", 1, 1, 2)]

        # Case-insensitive duplicate username rejected by uq_users_username_lower
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO users (username, password_hash, created_at) "
                        "VALUES ('Bob', 'hash_b2', :now)"
                    ),
                    {"now": now},
                )

        # Blank domain_name rejected by ck_domain_name_not_empty
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO domains (domain_name, is_primary, is_active, minimum, created_at, user_id) "
                        "VALUES ('   ', 0, 1, 1, :now, 1)"
                    ),
                    {"now": now},
                )

        # Case-insensitive active duplicate for same user rejected by uq_active_domain_name_per_user
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO domains (domain_name, is_primary, is_active, minimum, created_at, user_id) "
                        "VALUES ('coding', 0, 1, 1, :now, 1)"
                    ),
                    {"now": now},
                )

        # Archiving existing domain allows reusing its name for a new active domain
        with engine.begin() as conn:
            conn.execute(text("UPDATE domains SET is_active = 0 WHERE domain_id = 1"))
            conn.execute(
                text(
                    "INSERT INTO domains (domain_name, is_primary, is_active, minimum, created_at, user_id) "
                    "VALUES ('coding', 1, 1, 3, :now, 1)"
                ),
                {"now": now},
            )


def test_migration_0004_task_active_from_upgrade_and_downgrade(tmp_path):
    db_path = tmp_path / "migration_0004.db"
    db_url = f"sqlite:///{db_path}"
    alembic_cfg = _make_alembic_config(db_url)
    now = "2026-12-19 10:00:00"

    command.upgrade(alembic_cfg, "0003")

    with _sqlite_engine(db_url) as engine:
        task_cols_v3 = {c["name"] for c in inspect(engine).get_columns("tasks")}
        assert "active_from" not in task_cols_v3
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users (user_id, username, password_hash, created_at) "
                    "VALUES (1, 'alice', 'hash_a', :now)"
                ),
                {"now": now},
            )
            conn.execute(
                text(
                    "INSERT INTO domains (domain_id, domain_name, is_primary, is_active, minimum, created_at, user_id) "
                    "VALUES (1, 'Coding', 1, 1, 1, :now, 1)"
                ),
                {"now": now},
            )
            conn.execute(
                text(
                    "INSERT INTO tasks (task_id, description, is_mvd, is_active, created_at, domain_id, user_id) "
                    "VALUES (1, 'Existing task', 0, 1, :now, 1, 1)"
                ),
                {"now": now},
            )

    command.upgrade(alembic_cfg, "0004")

    with _sqlite_engine(db_url) as engine:
        task_cols_v4 = {c["name"]: c for c in inspect(engine).get_columns("tasks")}
        assert "active_from" in task_cols_v4
        assert task_cols_v4["active_from"]["nullable"] is True
        with engine.begin() as conn:
            existing = conn.execute(
                text("SELECT task_id, description, active_from FROM tasks WHERE task_id = 1")
            ).fetchone()
            assert existing == (1, "Existing task", None)
            conn.execute(
                text(
                    "INSERT INTO tasks (task_id, description, is_mvd, is_active, active_from, created_at, domain_id, user_id) "
                    "VALUES (2, 'Backfilled task', 1, 1, '2026-12-18', :now, 1, 1)"
                ),
                {"now": now},
            )
            backfilled = conn.execute(
                text("SELECT task_id, active_from FROM tasks WHERE task_id = 2")
            ).fetchone()
            assert backfilled == (2, "2026-12-18")

    command.downgrade(alembic_cfg, "0003")

    with _sqlite_engine(db_url) as engine:
        task_cols_after_down = {c["name"] for c in inspect(engine).get_columns("tasks")}
        assert "active_from" not in task_cols_after_down
        with engine.connect() as conn:
            rows = conn.execute(
                text("SELECT task_id, description FROM tasks ORDER BY task_id")
            ).fetchall()
        assert rows == [(1, "Existing task"), (2, "Backfilled task")]


SUPABASE_UUID_A = "6f1c9a52-3d0e-4c8b-9a51-2b7f4e0d1a11"
SUPABASE_UUID_B = "0b8e2d7c-91f4-4a3e-8c6d-5e2a1f9b7c22"
RLS_TABLES = (
    "users",
    "domains",
    "tasks",
    "days",
    "daily_logs",
    "domain_results",
    "alembic_version",
)


def test_migration_0005_supabase_identity_columns_upgrade_and_downgrade(tmp_path):
    db_path = tmp_path / "migration_0005.db"
    db_url = f"sqlite:///{db_path}"
    alembic_cfg = _make_alembic_config(db_url)
    now = "2026-12-20 10:00:00"

    command.upgrade(alembic_cfg, "0004")

    with _sqlite_engine(db_url) as engine:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users (user_id, username, password_hash, created_at) "
                    "VALUES (1, 'legacy', 'hash_legacy', :now)"
                ),
                {"now": now},
            )
            conn.execute(
                text(
                    "INSERT INTO domains (domain_id, domain_name, is_primary, is_active, minimum, created_at, user_id) "
                    "VALUES (1, 'Coding', 1, 1, 1, :now, 1)"
                ),
                {"now": now},
            )

    command.upgrade(alembic_cfg, "0005")

    with _sqlite_engine(db_url) as engine:
        user_cols = {c["name"]: c for c in inspect(engine).get_columns("users")}
        assert user_cols["supabase_user_id"]["nullable"] is True
        assert user_cols["email"]["nullable"] is True
        assert user_cols["display_name"]["nullable"] is True
        assert user_cols["password_hash"]["nullable"] is True

        with engine.begin() as conn:
            legacy = conn.execute(
                text(
                    "SELECT user_id, username, password_hash, supabase_user_id, email, display_name "
                    "FROM users WHERE user_id = 1"
                )
            ).fetchone()
            assert legacy == (1, "legacy", "hash_legacy", None, None, None)
            assert conn.execute(text("SELECT domain_name FROM domains")).scalar_one() == "Coding"

            # A Supabase-provisioned user needs no password hash.
            conn.execute(
                text(
                    "INSERT INTO users (user_id, username, password_hash, supabase_user_id, email, display_name, created_at) "
                    "VALUES (2, 'ada', NULL, :sub, 'ada@example.com', 'Ada', :now)"
                ),
                {"sub": SUPABASE_UUID_A.replace("-", ""), "now": now},
            )

        # The same Supabase identity cannot be linked to two users.
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO users (username, supabase_user_id, email, created_at) "
                        "VALUES ('ada2', :sub, 'other@example.com', :now)"
                    ),
                    {"sub": SUPABASE_UUID_A.replace("-", ""), "now": now},
                )

        # Email uniqueness is case- and whitespace-insensitive.
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO users (username, supabase_user_id, email, created_at) "
                        "VALUES ('ada3', :sub, ' ADA@Example.com ', :now)"
                    ),
                    {"sub": SUPABASE_UUID_B.replace("-", ""), "now": now},
                )

    command.downgrade(alembic_cfg, "0004")

    with _sqlite_engine(db_url) as engine:
        user_cols = {c["name"]: c for c in inspect(engine).get_columns("users")}
        assert {"supabase_user_id", "email", "display_name"}.isdisjoint(user_cols)
        assert user_cols["password_hash"]["nullable"] is False
        with engine.connect() as conn:
            rows = conn.execute(
                text("SELECT user_id, username, password_hash FROM users ORDER BY user_id")
            ).fetchall()
            version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        # Supabase-only users keep their row but get an unusable password placeholder.
        assert rows == [(1, "legacy", "hash_legacy"), (2, "ada", "!")]
        assert version == "0004"


def _offline_sql(db_url: str, revision_range: str, direction=command.upgrade) -> str:
    buffer = io.StringIO()
    config = Config(str(BACKEND_DIR / "alembic.ini"), output_buffer=buffer)
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", db_url)
    direction(config, revision_range, sql=True)
    return buffer.getvalue()


PG_URL = "postgresql+psycopg://u:p@localhost/postgres"


def test_migration_0005_enables_rls_on_every_public_table_on_postgres():
    pg_sql = _offline_sql(PG_URL, "0004:0005")
    for table in RLS_TABLES:
        assert f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY" in pg_sql
    # Deny-by-default: no Data API policies are created for anon/authenticated.
    assert "CREATE POLICY" not in pg_sql.upper()
    # SQLite has no RLS; test_migration_0005_supabase_identity_columns_upgrade_and_downgrade
    # proves the same revision applies cleanly there.


def test_migration_0005_downgrade_disables_rls_on_postgres():
    pg_sql = _offline_sql(PG_URL, "0005:0004", direction=command.downgrade)

    for table in RLS_TABLES:
        assert f"ALTER TABLE public.{table} DISABLE ROW LEVEL SECURITY" in pg_sql


def test_orm_models_match_migrated_schema(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'model_drift.db'}"
    alembic_cfg = _make_alembic_config(db_url)
    command.upgrade(alembic_cfg, "head")

    # Raises if autogenerate detects differences between app.models and head.
    command.check(alembic_cfg)
