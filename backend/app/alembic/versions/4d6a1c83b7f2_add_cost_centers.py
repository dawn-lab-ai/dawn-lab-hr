"""Add independent cost-center trees.

Revision ID: 4d6a1c83b7f2
Revises: 9f3c2a17d4e8
Create Date: 2026-12-12 18:30:00
"""

import sqlalchemy as sa
import sqlmodel.sql.sqltypes
from alembic import op

revision = "4d6a1c83b7f2"
down_revision = "9f3c2a17d4e8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cost_center",
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("code", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("code_key", sqlmodel.sql.sqltypes.AutoString(length=400), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("note", sqlmodel.sql.sqltypes.AutoString(length=2000), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "parent_id IS NULL OR parent_id <> id",
            name="cost_center_parent_not_self_check",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["company.id"],
            name="cost_center_company_id_fkey",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["parent_id", "company_id"],
            ["cost_center.id", "cost_center.company_id"],
            name="cost_center_parent_company_fk",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "company_id", name="cost_center_id_company_unique"),
        sa.UniqueConstraint(
            "company_id", "code_key", name="cost_center_company_code_unique"
        ),
    )
    op.create_index(
        "ix_cost_center_parent_id", "cost_center", ["parent_id"], unique=False
    )
    op.create_table(
        "cost_center_code_reservation",
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("code_key", sqlmodel.sql.sqltypes.AutoString(length=400), nullable=False),
        sa.PrimaryKeyConstraint("company_id", "code_key"),
    )


def downgrade() -> None:
    op.drop_table("cost_center_code_reservation")
    op.drop_index("ix_cost_center_parent_id", table_name="cost_center")
    op.drop_table("cost_center")
