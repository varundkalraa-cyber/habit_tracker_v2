"""add is_recurring column to tasks for recurring vs one-off tasks

Adds ``is_recurring`` (boolean, default true) to ``tasks``. Recurring tasks
appear on every calendar date on or after ``active_from``; one-off tasks
(``is_recurring = false``) appear only on their ``active_from`` date (and
remain visible in history on any date with an existing DailyLog).

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-23 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0007"
down_revision: Union[str, Sequence[str], None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("tasks", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "is_recurring",
                sa.Boolean(),
                nullable=False,
                server_default=sa.true(),
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("tasks", schema=None) as batch_op:
        batch_op.drop_column("is_recurring")
