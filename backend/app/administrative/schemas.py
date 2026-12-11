import uuid

from pydantic import field_validator
from sqlmodel import Field, SQLModel

from app.administrative.codes import normalize_code


class CompanyCreate(SQLModel):
    code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        return normalize_code(value) if isinstance(value, str) else value


class CompanyPublic(SQLModel):
    id: uuid.UUID
    code: str
    name: str
    is_active: bool


class CompaniesPublic(SQLModel):
    data: list[CompanyPublic]
    count: int
