"""supabase identity columns on users and deny-by-default RLS

Adds the Supabase Auth identity (``supabase_user_id``), a case-insensitively
unique ``email`` and an optional ``display_name`` to ``users`` while keeping
the internal integer primary key, and makes the legacy ``password_hash``
nullable. On PostgreSQL it also enables Row Level Security, without any
policies, on every table in ``public`` so Supabase's Data API (anon /
authenticated roles) can read nothing; the backend connects as the table
owner and is unaffected.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-20 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005"
down_revision: Union[str, Sequence[str], None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Every table in the public schema, including Alembic's bookkeeping table,
# which Supabase advisors would otherwise flag as exposed.
RLS_TABLES = (
    "users",
    "domains",
    "tasks",
    "days",
    "daily_logs",
    "domain_results",
    "alembic_version",
)

# Unusable password hash for Supabase-only users when downgrading to a schema
# where password_hash is NOT NULL (non-empty to satisfy ck_password_hash_not_empty).
_UNUSABLE_PASSWORD_HASH = "!"


def _is_postgresql() -> bool:
    return op.get_context().dialect.name == "postgresql"


def _is_sqlite() -> bool:
    return op.get_context().dialect.name == "sqlite"


# SQLite batch mode recreates the table and silently loses expression indexes,
# so there the case-insensitive username index is dropped and rebuilt around it.
def _drop_username_index() -> None:
    op.drop_index("uq_users_username_lower", table_name="users")


def _create_username_index() -> None:
    op.create_index(
        "uq_users_username_lower",
        "users",
        [sa.text("lower(trim(username))")],
        unique=True,
    )


def upgrade() -> None:
    if _is_sqlite():
        _drop_username_index()
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(sa.Column("supabase_user_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("email", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("display_name", sa.String(length=100), nullable=True))
        batch_op.alter_column(
            "password_hash",
            existing_type=sa.String(length=255),
            nullable=True,
        )
        batch_op.create_unique_constraint("uq_users_supabase_user_id", ["supabase_user_id"])

    if _is_sqlite():
        _create_username_index()
    op.create_index(
        "uq_users_email_lower",
        "users",
        [sa.text("lower(trim(email))")],
        unique=True,
    )

    if _is_postgresql():
        for table in RLS_TABLES:
            op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    if _is_postgresql():
        for table in RLS_TABLES:
            op.execute(f"ALTER TABLE public.{table} DISABLE ROW LEVEL SECURITY")

    op.drop_index("uq_users_email_lower", table_name="users")
    if _is_sqlite():
        _drop_username_index()

    op.execute(
        sa.text(
            f"UPDATE users SET password_hash = '{_UNUSABLE_PASSWORD_HASH}' WHERE password_hash IS NULL"
        )
    )

    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_constraint("uq_users_supabase_user_id", type_="unique")
        batch_op.alter_column(
            "password_hash",
            existing_type=sa.String(length=255),
            nullable=False,
        )
        batch_op.drop_column("display_name")
        batch_op.drop_column("email")
        batch_op.drop_column("supabase_user_id")

    if _is_sqlite():
        _create_username_index()
