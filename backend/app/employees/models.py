import uuid
from datetime import date
from enum import StrEnum
from typing import Literal

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, String, UniqueConstraint
from sqlmodel import Field, SQLModel


class EmployeeStatus(StrEnum):
    PROBATION = "probation"
    ACTIVE = "active"
    TERMINATED = "terminated"


class Employee(SQLModel, table=True):
    __tablename__ = "employee"
    __table_args__ = (
        CheckConstraint(
            "status IN ('probation', 'active', 'terminated')",
            name="employee_status_check",
        ),
        CheckConstraint(
            "gender IS NULL OR gender IN ('male', 'female')",
            name="employee_gender_check",
        ),
        CheckConstraint(
            "(status IN ('probation', 'active') AND termination_date IS NULL) "
            "OR (status = 'terminated' AND termination_date IS NOT NULL "
            "AND termination_date >= hire_date)",
            name="employee_status_dates_check",
        ),
        CheckConstraint(
            "supervisor_id IS NULL OR supervisor_id <> id",
            name="employee_supervisor_not_self_check",
        ),
        ForeignKeyConstraint(
            ["department_id", "company_id"],
            ["department.id", "department.company_id"],
            name="employee_department_company_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["position_id", "company_id"],
            ["position.id", "position.company_id"],
            name="employee_position_company_fk",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("code_key", name="employee_code_unique"),
        UniqueConstraint("id", "company_id", name="employee_id_company_unique"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid7, primary_key=True)
    code: str = Field(max_length=100)
    code_key: str = Field(max_length=400)
    name: str = Field(max_length=255)
    gender: Literal["male", "female"] | None = Field(default=None, sa_type=String(20))
    status: EmployeeStatus = Field(sa_type=String(20))
    hire_date: date
    termination_date: date | None = None
    company_id: uuid.UUID = Field(foreign_key="company.id", ondelete="RESTRICT")
    department_id: uuid.UUID
    position_id: uuid.UUID
    supervisor_id: uuid.UUID | None = Field(
        default=None, foreign_key="employee.id", ondelete="RESTRICT", index=True
    )
    cost_center_id: uuid.UUID | None = Field(
        default=None, foreign_key="cost_center.id", ondelete="RESTRICT", index=True
    )
    version: int = Field(default=1, sa_column_kwargs={"server_default": "1"})


class EmployeeCodeReservation(SQLModel, table=True):
    """A permanent group-wide allocation with no employee foreign key."""

    __tablename__ = "employee_code_reservation"

    code_key: str = Field(max_length=400, primary_key=True)
