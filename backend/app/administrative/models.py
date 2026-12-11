import uuid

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
