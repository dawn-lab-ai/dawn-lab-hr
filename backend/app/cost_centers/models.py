import uuid

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, UniqueConstraint
from sqlmodel import Field, SQLModel


class CostCenter(SQLModel, table=True):
    __tablename__ = "cost_center"
    __table_args__ = (
        CheckConstraint(
            "parent_id IS NULL OR parent_id <> id",
            name="cost_center_parent_not_self_check",
        ),
        ForeignKeyConstraint(
            ["parent_id", "company_id"],
            ["cost_center.id", "cost_center.company_id"],
            name="cost_center_parent_company_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["manager_id", "company_id"],
            ["employee.id", "employee.company_id"],
            name="cost_center_manager_company_fk",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "company_id", name="cost_center_id_company_unique"),
        UniqueConstraint(
            "company_id", "code_key", name="cost_center_company_code_unique"
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid7, primary_key=True)
    company_id: uuid.UUID = Field(foreign_key="company.id", ondelete="RESTRICT")
    code: str = Field(max_length=100)
    code_key: str = Field(max_length=400)
    name: str = Field(max_length=255)
    parent_id: uuid.UUID | None = Field(default=None, index=True)
    manager_id: uuid.UUID | None = Field(default=None, index=True)
    sort_order: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    note: str | None = Field(default=None, max_length=2000)
    is_active: bool = True
    version: int = Field(default=1, sa_column_kwargs={"server_default": "1"})


class CostCenterCodeReservation(SQLModel, table=True):
    """Permanent company-scoped allocation that outlives companies and centers."""

    __tablename__ = "cost_center_code_reservation"

    company_id: uuid.UUID = Field(primary_key=True)
    code_key: str = Field(max_length=400, primary_key=True)
