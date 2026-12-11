"""Add administrative departments.

Revision ID: c5d2f6a91e40
Revises: b3f8a3e3f21b
Create Date: 2026-12-11 17:48:00
"""

import sqlalchemy as sa
import sqlmodel.sql.sqltypes
from alembic import op

revision = "c5d2f6a91e40"
down_revision = "b3f8a3e3f21b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "department",
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("code", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("code_key", sqlmodel.sql.sqltypes.AutoString(length=400), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "parent_id IS NULL OR parent_id <> id",
            name="department_parent_not_self_check",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["company.id"],
            name="department_company_id_fkey",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["parent_id", "company_id"],
            ["department.id", "department.company_id"],
            name="department_parent_company_fk",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "company_id", name="department_id_company_unique"),
        sa.UniqueConstraint(
            "company_id", "code_key", name="department_company_code_unique"
        ),
    )
    op.create_index(
        "ix_department_parent_id", "department", ["parent_id"], unique=False
    )
    op.create_table(
        "department_code_reservation",
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("code_key", sqlmodel.sql.sqltypes.AutoString(length=400), nullable=False),
        sa.PrimaryKeyConstraint("company_id", "code_key"),
    )


def downgrade() -> None:
    op.drop_table("department_code_reservation")
    op.drop_index("ix_department_parent_id", table_name="department")
    op.drop_table("department")
