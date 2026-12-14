"""domain archiving and active name uniqueness

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-14 00:01:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("domains", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "is_active",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("1"),
            )
        )
        batch_op.create_check_constraint(
            "ck_domain_name_not_empty",
            "length(trim(domain_name)) > 0",
        )

    op.create_index(
        "uq_active_domain_name_per_user",
        "domains",
        ["user_id", sa.text("lower(domain_name)")],
        unique=True,
        sqlite_where=sa.text("is_active = 1"),
        postgresql_where=sa.text("is_active = true"),
    )


def downgrade() -> None:
    op.drop_index("uq_active_domain_name_per_user", table_name="domains")
    with op.batch_alter_table("domains", schema=None) as batch_op:
        batch_op.drop_constraint("ck_domain_name_not_empty", type_="check")
        batch_op.drop_column("is_active")
