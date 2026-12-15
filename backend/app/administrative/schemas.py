import uuid

from pydantic import field_validator
from sqlmodel import Field, SQLModel
from sqlmodel._compat import SQLModelConfig

from app.administrative.codes import normalize_code
from app.employees.responsibilities import EmployeeResponsibilityPublic


class CompanyCreate(SQLModel):
    code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        return normalize_code(value) if isinstance(value, str) else value


class CompanyCodeLookup(SQLModel):
    code: str = Field(min_length=1, max_length=100)

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        return normalize_code(value) if isinstance(value, str) else value


class CompanyUpdate(SQLModel):
    name: str = Field(min_length=1, max_length=255)
    version: int = Field(ge=1)


class CompanyCommand(SQLModel):
    version: int = Field(ge=1)


class CompanyCodeCorrection(SQLModel):
    code: str = Field(min_length=1, max_length=100)
    version: int = Field(ge=1)

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        return normalize_code(value) if isinstance(value, str) else value


class CompanyPublic(SQLModel):
    id: uuid.UUID
    code: str
    name: str
    is_active: bool
    version: int


class CompaniesPublic(SQLModel):
    data: list[CompanyPublic]
    count: int


class DepartmentCreate(SQLModel):
    company_id: uuid.UUID
    code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)
    parent_id: uuid.UUID | None = None
    sort_order: int = 0

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        return normalize_code(value) if isinstance(value, str) else value


class DepartmentCodeLookup(SQLModel):
    company_id: uuid.UUID
    code: str = Field(min_length=1, max_length=100)

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        return normalize_code(value) if isinstance(value, str) else value


class DepartmentUpdate(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    name: str = Field(min_length=1, max_length=255)
    sort_order: int
    version: int = Field(ge=1)


class DepartmentCommand(SQLModel):
    version: int = Field(ge=1)


class DepartmentCodeCorrection(SQLModel):
    code: str = Field(min_length=1, max_length=100)
    version: int = Field(ge=1)

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        return normalize_code(value) if isinstance(value, str) else value


class DepartmentParentUpdate(SQLModel):
    parent_id: uuid.UUID | None
    version: int = Field(ge=1)


class DepartmentManagerUpdate(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    manager_id: uuid.UUID | None
    version: int = Field(ge=1)


class DepartmentPublic(SQLModel):
    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name: str
    parent_id: uuid.UUID | None
    manager_id: uuid.UUID | None
    manager: EmployeeResponsibilityPublic | None
    sort_order: int
    is_active: bool
    version: int


class DepartmentsPublic(SQLModel):
    data: list[DepartmentPublic]
    count: int
