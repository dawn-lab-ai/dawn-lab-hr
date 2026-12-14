"""Add employee onboarding archives.

Revision ID: e5a1c07e25b9
Revises: 4d6a1c83b7f2
Create Date: 2026-12-13 09:00:00
"""

import sqlalchemy as sa
import sqlmodel.sql.sqltypes
from alembic import op

revision = "e5a1c07e25b9"
down_revision = "4d6a1c83b7f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "position_id_company_unique", "position", ["id", "company_id"]
    )
    op.create_table(
        "employee",
        sa.Column("code", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("code_key", sqlmodel.sql.sqltypes.AutoString(length=400), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("gender", sa.String(length=20), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("hire_date", sa.Date(), nullable=False),
        sa.Column("termination_date", sa.Date(), nullable=True),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=False),
        sa.Column("position_id", sa.Uuid(), nullable=False),
        sa.Column("supervisor_id", sa.Uuid(), nullable=True),
        sa.Column("cost_center_id", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "gender IS NULL OR gender IN ('male', 'female')",
            name="employee_gender_check",
        ),
        sa.CheckConstraint(
            "status IN ('probation', 'active', 'terminated')",
            name="employee_status_check",
        ),
        sa.CheckConstraint(
            "(status IN ('probation', 'active') AND termination_date IS NULL) "
            "OR (status = 'terminated' AND termination_date IS NOT NULL "
            "AND termination_date >= hire_date)",
            name="employee_status_dates_check",
        ),
        sa.CheckConstraint(
            "supervisor_id IS NULL OR supervisor_id <> id",
            name="employee_supervisor_not_self_check",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["company.id"], name="employee_company_id_fkey",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["cost_center_id"], ["cost_center.id"],
            name="employee_cost_center_id_fkey", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["department_id", "company_id"],
            ["department.id", "department.company_id"],
            name="employee_department_company_fk", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["position_id", "company_id"], ["position.id", "position.company_id"],
            name="employee_position_company_fk", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["supervisor_id"], ["employee.id"],
            name="employee_supervisor_id_fkey", ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code_key", name="employee_code_unique"),
    )
    op.create_index(
        "ix_employee_cost_center_id", "employee", ["cost_center_id"], unique=False
    )
    op.create_index(
        "ix_employee_supervisor_id", "employee", ["supervisor_id"], unique=False
    )
    op.create_table(
        "employee_code_reservation",
        sa.Column("code_key", sqlmodel.sql.sqltypes.AutoString(length=400), nullable=False),
        sa.PrimaryKeyConstraint("code_key"),
    )


def downgrade() -> None:
    op.drop_table("employee_code_reservation")
    op.drop_index("ix_employee_supervisor_id", table_name="employee")
    op.drop_index("ix_employee_cost_center_id", table_name="employee")
    op.drop_table("employee")
    op.drop_constraint(
        "position_id_company_unique", "position", type_="unique"
    )
