"""Add company version.

Revision ID: b3f8a3e3f21b
Revises: a7c42e91f630
Create Date: 2026-12-11 14:02:00
"""

import sqlalchemy as sa
from alembic import op

revision = "b3f8a3e3f21b"
down_revision = "a7c42e91f630"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "company",
        sa.Column(
            "version", sa.Integer(), nullable=False, server_default=sa.text("1")
        ),
    )


def downgrade() -> None:
    op.drop_column("company", "version")
