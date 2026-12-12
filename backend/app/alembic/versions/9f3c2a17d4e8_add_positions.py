"""Add company-shared positions.

Revision ID: 9f3c2a17d4e8
Revises: c5d2f6a91e40
Create Date: 2026-12-11 22:10:00
"""

import sqlalchemy as sa
import sqlmodel.sql.sqltypes
from alembic import op

revision = "9f3c2a17d4e8"
down_revision = "c5d2f6a91e40"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "position",
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("code", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("code_key", sqlmodel.sql.sqltypes.AutoString(length=400), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["company.id"],
            name="position_company_id_fkey",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "company_id", "code_key", name="position_company_code_unique"
        ),
    )
    op.create_table(
        "position_code_reservation",
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("code_key", sqlmodel.sql.sqltypes.AutoString(length=400), nullable=False),
        sa.PrimaryKeyConstraint("company_id", "code_key"),
    )


def downgrade() -> None:
    op.drop_table("position_code_reservation")
    op.drop_table("position")
