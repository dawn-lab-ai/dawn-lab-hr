import uuid

from pydantic import field_validator
from sqlmodel import Field, SQLModel
from sqlmodel._compat import SQLModelConfig

from app.administrative.codes import normalize_code
from app.employees.responsibilities import EmployeeResponsibilityPublic


class CostCenterCreate(SQLModel):
    company_id: uuid.UUID
    code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)
    parent_id: uuid.UUID | None = None
    sort_order: int = 0
    note: str | None = Field(default=None, max_length=2000)

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        return normalize_code(value) if isinstance(value, str) else value


class CostCenterCodeLookup(SQLModel):
    company_id: uuid.UUID
    code: str = Field(min_length=1, max_length=100)

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        return normalize_code(value) if isinstance(value, str) else value


class CostCenterUpdate(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    name: str = Field(min_length=1, max_length=255)
    sort_order: int
    note: str | None = Field(max_length=2000)
    version: int = Field(ge=1)


class CostCenterCommand(SQLModel):
    version: int = Field(ge=1)


class CostCenterCodeCorrection(SQLModel):
    code: str = Field(min_length=1, max_length=100)
    version: int = Field(ge=1)

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        return normalize_code(value) if isinstance(value, str) else value


class CostCenterParentUpdate(SQLModel):
    parent_id: uuid.UUID | None
    version: int = Field(ge=1)


class CostCenterManagerUpdate(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    manager_id: uuid.UUID | None
    version: int = Field(ge=1)


class CostCenterMigrateDeleteCommand(SQLModel):
    """Migrate every working current cost reference, then delete the source.

    A null ``target_cost_center_id`` moves all working current references to
    the neutral "unassigned" state; otherwise they all move to the same
    currently available cost center in any company of the group. Termination
    snapshot references are never migrated and keep blocking the deletion.
    """

    model_config = SQLModelConfig(extra="forbid")

    target_cost_center_id: uuid.UUID | None = None
    version: int = Field(ge=1)


class CostCenterPublic(SQLModel):
    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name: str
    parent_id: uuid.UUID | None
    manager_id: uuid.UUID | None
    manager: EmployeeResponsibilityPublic | None
    sort_order: int
    note: str | None
    is_active: bool
    version: int


class CostCentersPublic(SQLModel):
    data: list[CostCenterPublic]
    count: int
