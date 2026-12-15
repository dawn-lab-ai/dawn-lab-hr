"""Add nullable department and cost-center manager relations.

Revision ID: b7e9c4a21d30
Revises: e5a1c07e25b9
Create Date: 2026-12-15 10:55:00
"""

import sqlalchemy as sa
from alembic import op

revision = "b7e9c4a21d30"
down_revision = "e5a1c07e25b9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "employee_id_company_unique", "employee", ["id", "company_id"]
    )
    op.add_column("department", sa.Column("manager_id", sa.Uuid(), nullable=True))
    op.create_index(
        "ix_department_manager_id", "department", ["manager_id"], unique=False
    )
    op.create_foreign_key(
        "department_manager_company_fk",
        "department",
        "employee",
        ["manager_id", "company_id"],
        ["id", "company_id"],
        ondelete="RESTRICT",
    )
    op.add_column("cost_center", sa.Column("manager_id", sa.Uuid(), nullable=True))
    op.create_index(
        "ix_cost_center_manager_id", "cost_center", ["manager_id"], unique=False
    )
    op.create_foreign_key(
        "cost_center_manager_company_fk",
        "cost_center",
        "employee",
        ["manager_id", "company_id"],
        ["id", "company_id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(
        "cost_center_manager_company_fk", "cost_center", type_="foreignkey"
    )
    op.drop_index("ix_cost_center_manager_id", table_name="cost_center")
    op.drop_column("cost_center", "manager_id")
    op.drop_constraint(
        "department_manager_company_fk", "department", type_="foreignkey"
    )
    op.drop_index("ix_department_manager_id", table_name="department")
    op.drop_column("department", "manager_id")
    op.drop_constraint(
        "employee_id_company_unique", "employee", type_="unique"
    )
