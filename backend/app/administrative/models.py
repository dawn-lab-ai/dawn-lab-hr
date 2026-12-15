import uuid

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, UniqueConstraint
from sqlmodel import Field, SQLModel


class Company(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid7, primary_key=True)
    code: str = Field(max_length=100)
    code_key: str = Field(max_length=400, unique=True)
    name: str = Field(max_length=255)
    is_active: bool = True
    version: int = Field(default=1, sa_column_kwargs={"server_default": "1"})


class CompanyCodeReservation(SQLModel, table=True):
    """A permanent allocation with no foreign key to the current company."""

    __tablename__ = "company_code_reservation"

    code_key: str = Field(max_length=400, primary_key=True)


class Department(SQLModel, table=True):
    __table_args__ = (
        CheckConstraint(
            "parent_id IS NULL OR parent_id <> id",
            name="department_parent_not_self_check",
        ),
        ForeignKeyConstraint(
            ["parent_id", "company_id"],
            ["department.id", "department.company_id"],
            name="department_parent_company_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["manager_id", "company_id"],
            ["employee.id", "employee.company_id"],
            name="department_manager_company_fk",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "company_id", name="department_id_company_unique"),
        UniqueConstraint(
            "company_id", "code_key", name="department_company_code_unique"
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
    is_active: bool = True
    version: int = Field(default=1, sa_column_kwargs={"server_default": "1"})


class DepartmentCodeReservation(SQLModel, table=True):
    """Permanent company-scoped allocation that outlives companies and departments."""

    __tablename__ = "department_code_reservation"

    company_id: uuid.UUID = Field(primary_key=True)
    code_key: str = Field(max_length=400, primary_key=True)
