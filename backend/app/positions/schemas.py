import uuid

from pydantic import field_validator
from sqlmodel import Field, SQLModel
from sqlmodel._compat import SQLModelConfig

from app.administrative.codes import normalize_code


class PositionCodeBase(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    code: str = Field(min_length=1, max_length=100)

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        return normalize_code(value) if isinstance(value, str) else value


class PositionCreate(PositionCodeBase):
    company_id: uuid.UUID
    name: str = Field(min_length=1, max_length=255)


class PositionCodeLookup(PositionCodeBase):
    company_id: uuid.UUID


class PositionUpdate(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    name: str = Field(min_length=1, max_length=255)
    version: int = Field(ge=1)


class PositionCommand(SQLModel):
    model_config = SQLModelConfig(extra="forbid")

    version: int = Field(ge=1)


class PositionCodeCorrection(PositionCodeBase):
    version: int = Field(ge=1)


class PositionPublic(SQLModel):
    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name: str
    is_active: bool
    version: int


class PositionsPublic(SQLModel):
    data: list[PositionPublic]
    count: int
