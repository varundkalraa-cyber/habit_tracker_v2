"""v1 baseline schema

Revision ID: 0001
Revises:
Create Date: 2026-12-14 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("user_id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("username", sa.String(length=60), nullable=False),
        sa.Column("password_hash", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("username"),
        sa.CheckConstraint("length(trim(username)) > 0", name="ck_username_not_empty"),
        sa.CheckConstraint("length(trim(password_hash)) > 0", name="ck_password_hash_not_empty"),
    )

    op.create_table(
        "domains",
        sa.Column("domain_id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("domain_name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
        sa.Column("minimum", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=False),
        sa.CheckConstraint("minimum >= 1", name="ck_domain_minimum_positive"),
    )

    op.create_table(
        "days",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.user_id"), primary_key=True, nullable=False),
        sa.Column("date", sa.Date(), primary_key=True, nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "tasks",
        sa.Column("task_id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("is_mvd", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("domain_id", sa.Integer(), sa.ForeignKey("domains.domain_id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=False),
        sa.CheckConstraint("length(trim(description)) > 0", name="description_not_blank"),
    )
    op.create_index("ix_tasks_task_id", "tasks", ["task_id"], unique=False)

    op.create_table(
        "daily_logs",
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("tasks.task_id"), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.user_id"), primary_key=True, nullable=False),
        sa.Column("date", sa.Date(), primary_key=True, nullable=False),
        sa.Column("completed", sa.Boolean(), nullable=False),
        sa.Column("feedback", sa.String(length=200), nullable=True),
    )

    op.create_table(
        "domain_results",
        sa.Column("domain_id", sa.Integer(), sa.ForeignKey("domains.domain_id"), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.user_id"), primary_key=True, nullable=False),
        sa.Column("date", sa.Date(), primary_key=True, nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("mvd_reason", sa.String(length=255), nullable=True),
        sa.CheckConstraint("status IN ('WIN', 'LOSS', 'MVD')", name="valid_domain_result_status"),
        sa.CheckConstraint(
            "status != 'MVD' OR (mvd_reason IS NOT NULL AND length(trim(mvd_reason)) > 0)",
            name="ck_mvd_reason_required",
        ),
    )


def downgrade() -> None:
    op.drop_table("domain_results")
    op.drop_table("daily_logs")
    op.drop_index("ix_tasks_task_id", table_name="tasks")
    op.drop_table("tasks")
    op.drop_table("days")
    op.drop_table("domains")
    op.drop_table("users")
