"""allow minimum = 0 for secondary domains

Relaxes the check constraint on ``domains.minimum`` so Secondary Domains
(``is_primary = false``) may set ``minimum = 0`` while Primary Domains
(``is_primary = true``) continue to require ``minimum >= 1``.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-22 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0006"
down_revision: Union[str, Sequence[str], None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _is_sqlite() -> bool:
    return op.get_context().dialect.name == "sqlite"


def _drop_active_domain_name_index_sqlite() -> None:
    op.drop_index("uq_active_domain_name_per_user", table_name="domains")


def _create_active_domain_name_index_sqlite() -> None:
    op.create_index(
        "uq_active_domain_name_per_user",
        "domains",
        ["user_id", sa.text("lower(domain_name)")],
        unique=True,
        sqlite_where=sa.text("is_active = 1"),
    )


def upgrade() -> None:
    if _is_sqlite():
        _drop_active_domain_name_index_sqlite()
        with op.batch_alter_table("domains", schema=None) as batch_op:
            batch_op.drop_constraint("ck_domain_minimum_positive", type_="check")
            batch_op.create_check_constraint(
                "ck_domain_minimum_valid",
                "minimum >= 0 AND (NOT is_primary OR minimum >= 1)",
            )
        _create_active_domain_name_index_sqlite()
    else:
        op.drop_constraint("ck_domain_minimum_positive", "domains", type_="check")
        op.create_check_constraint(
            "ck_domain_minimum_valid",
            "domains",
            "minimum >= 0 AND (NOT is_primary OR minimum >= 1)",
        )


def downgrade() -> None:
    op.execute(sa.text("UPDATE domains SET minimum = 1 WHERE minimum < 1"))
    if _is_sqlite():
        _drop_active_domain_name_index_sqlite()
        with op.batch_alter_table("domains", schema=None) as batch_op:
            batch_op.drop_constraint("ck_domain_minimum_valid", type_="check")
            batch_op.create_check_constraint(
                "ck_domain_minimum_positive",
                "minimum >= 1",
            )
        _create_active_domain_name_index_sqlite()
    else:
        op.drop_constraint("ck_domain_minimum_valid", "domains", type_="check")
        op.create_check_constraint(
            "ck_domain_minimum_positive",
            "domains",
            "minimum >= 1",
        )
