import uuid
from datetime import date
from typing import Literal

from pydantic import field_validator, model_validator
from sqlmodel import Field, SQLModel
from sqlmodel._compat import SQLModelConfig

from app.administrative.codes import normalize_code
from app.administrative.schemas import CompanyPublic, DepartmentPublic
from app.employees.models import EmployeeStatus
from app.positions.schemas import PositionPublic


class EmployeeCreate(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)
    gender: Literal["male", "female"] | None = None
    status: Literal[EmployeeStatus.PROBATION, EmployeeStatus.ACTIVE]
    hire_date: date
    company_id: uuid.UUID
    department_id: uuid.UUID
    position_id: uuid.UUID
    supervisor_id: uuid.UUID | None = None
    cost_center_id: uuid.UUID | None = None

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        return normalize_code(value) if isinstance(value, str) else value


class EmployeeUpdate(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=255)
    gender: Literal["male", "female"] | None = None
    department_id: uuid.UUID | None = None
    position_id: uuid.UUID | None = None
    supervisor_id: uuid.UUID | None = None
    cost_center_id: uuid.UUID | None = None
    version: int = Field(ge=1)

    @field_validator("name", "department_id", "position_id")
    @classmethod
    def _reject_explicit_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("field cannot be null")
        return value


class EmployeeCommand(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    version: int = Field(ge=1)


class EmployeeTransferCommand(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    company_id: uuid.UUID
    department_id: uuid.UUID
    position_id: uuid.UUID
    supervisor_id: uuid.UUID | None
    version: int = Field(ge=1)


class EmployeeTerminateCommand(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    termination_date: date
    version: int = Field(ge=1)


class EmployeeRehireCommand(SQLModel):
    """Explicit confirmation of every current value for re-onboarding."""

    model_config = SQLModelConfig(extra="forbid")

    status: Literal[EmployeeStatus.PROBATION, EmployeeStatus.ACTIVE]
    hire_date: date
    company_id: uuid.UUID
    department_id: uuid.UUID
    position_id: uuid.UUID
    supervisor_id: uuid.UUID | None = None
    cost_assignment: Literal["keep", "change", "unassigned"]
    cost_center_id: uuid.UUID | None = None
    version: int = Field(ge=1)

    @model_validator(mode="after")
    def _match_cost_choice_with_cost_center(self) -> EmployeeRehireCommand:
        if self.cost_assignment == "change" and self.cost_center_id is None:
            raise ValueError(
                "cost center is required when changing the cost assignment"
            )
        if self.cost_assignment != "change" and self.cost_center_id is not None:
            raise ValueError(
                "cost center must be omitted unless changing the cost assignment"
            )
        return self


class EmployeeCostMigrationItem(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    employee_id: uuid.UUID
    version: int = Field(ge=1)


class EmployeeCostMigrationCommand(SQLModel):
    """All-or-nothing batch reassignment of current cost attribution.

    The command carries each selected working employee's expected version. An
    empty ``cost_center_id`` moves the whole batch to the neutral "unassigned"
    state; otherwise every selected employee moves to the same currently
    available cost center in any company of the group.
    """

    model_config = SQLModelConfig(extra="forbid")

    employees: list[EmployeeCostMigrationItem] = Field(min_length=1)
    cost_center_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _reject_duplicate_employees(self) -> EmployeeCostMigrationCommand:
        employee_ids = [item.employee_id for item in self.employees]
        if len(employee_ids) != len(set(employee_ids)):
            raise ValueError("employees must not repeat an employee")
        return self


class EmployeeCodeCorrection(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    code: str = Field(min_length=1, max_length=100)
    version: int = Field(ge=1)

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        return normalize_code(value) if isinstance(value, str) else value


class EmployeeDateCorrection(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    hire_date: date | None = None
    termination_date: date | None = None
    version: int = Field(ge=1)

    @field_validator("hire_date")
    @classmethod
    def _reject_explicit_null_hire_date(cls, value: object) -> object:
        if value is None:
            raise ValueError("field cannot be null")
        return value

    @model_validator(mode="after")
    def _require_a_date(self) -> EmployeeDateCorrection:
        if "hire_date" not in self.model_fields_set and (
            "termination_date" not in self.model_fields_set
        ):
            raise ValueError("at least one date must be provided")
        return self


class EmployeeSnapshotCorrection(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    company_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    position_id: uuid.UUID | None = None
    supervisor_id: uuid.UUID | None = None
    cost_center_id: uuid.UUID | None = None
    version: int = Field(ge=1)

    @field_validator("company_id", "department_id", "position_id")
    @classmethod
    def _reject_explicit_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("field cannot be null")
        return value

    @model_validator(mode="after")
    def _require_a_snapshot_field(self) -> EmployeeSnapshotCorrection:
        if not self.model_fields_set - {"version"}:
            raise ValueError("at least one snapshot field must be provided")
        return self


class EmployeeQuery(SQLModel):
    company_id: uuid.UUID | None = None
    cost_company_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    department_scope: Literal["subtree", "current"] = "subtree"
    cost_center_id: uuid.UUID | None = None
    cost_center_scope: Literal["subtree", "current"] = "subtree"
    skip: int = Field(default=0, ge=0)
    limit: int = Field(default=100, ge=1, le=100)
    sort_by: Literal["code"] = "code"
    sort_order: Literal["asc", "desc"] = "asc"


class EmployeeSupervisorPublic(SQLModel):
    id: uuid.UUID
    code: str
    name: str
    status: EmployeeStatus


class CostCenterPathNodePublic(SQLModel):
    id: uuid.UUID
    code: str
    name: str


class EmployeeCostCenterPublic(SQLModel):
    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name: str
    is_active: bool
    path: list[CostCenterPathNodePublic]


class EmployeePublic(SQLModel):
    id: uuid.UUID
    code: str
    name: str
    gender: Literal["male", "female"] | None
    status: EmployeeStatus
    hire_date: date
    termination_date: date | None
    company: CompanyPublic
    department: DepartmentPublic
    position: PositionPublic
    supervisor: EmployeeSupervisorPublic | None
    cost_center: EmployeeCostCenterPublic | None
    version: int


class EmployeesPublic(SQLModel):
    data: list[EmployeePublic]
    count: int
