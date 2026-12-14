import uuid

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class Position(SQLModel, table=True):
    __table_args__ = (
        UniqueConstraint("id", "company_id", name="position_id_company_unique"),
        UniqueConstraint("company_id", "code_key", name="position_company_code_unique"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid7, primary_key=True)
    company_id: uuid.UUID = Field(foreign_key="company.id", ondelete="RESTRICT")
    code: str = Field(max_length=100)
    code_key: str = Field(max_length=400)
    name: str = Field(max_length=255)
    is_active: bool = True
    version: int = Field(default=1, sa_column_kwargs={"server_default": "1"})


class PositionCodeReservation(SQLModel, table=True):
    """Permanent company-scoped allocation that outlives companies and positions."""

    __tablename__ = "position_code_reservation"

    company_id: uuid.UUID = Field(primary_key=True)
    code_key: str = Field(max_length=400, primary_key=True)
