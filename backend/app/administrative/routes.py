import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.administrative import service
from app.administrative.schemas import (
    CompaniesPublic,
    CompanyCodeCorrection,
    CompanyCodeLookup,
    CompanyCommand,
    CompanyCreate,
    CompanyPublic,
    CompanyUpdate,
)
from app.api.deps import CurrentUser, SessionDep

router = APIRouter(prefix="/administrative/companies", tags=["administrative"])


@router.post("/", response_model=CompanyPublic, status_code=status.HTTP_201_CREATED)
def create_company(
    *, session: SessionDep, current_user: CurrentUser, company_in: CompanyCreate
) -> CompanyPublic:
    return service.create_company(
        session=session, operator=current_user, company_in=company_in
    )


@router.get("/", response_model=CompaniesPublic)
def read_companies(session: SessionDep, current_user: CurrentUser) -> CompaniesPublic:
    return service.list_companies(session=session, operator=current_user)


@router.get("/resolve/", response_model=CompanyPublic)
def read_company_by_code(
    session: SessionDep,
    current_user: CurrentUser,
    lookup: Annotated[CompanyCodeLookup, Query()],
) -> CompanyPublic:
    return service.get_company_by_code(
        session=session, operator=current_user, code=lookup.code
    )


@router.get("/{company_id}", response_model=CompanyPublic)
def read_company(
    company_id: uuid.UUID, session: SessionDep, current_user: CurrentUser
) -> CompanyPublic:
    return service.get_company(
        session=session, operator=current_user, company_id=company_id
    )


@router.patch("/{company_id}", response_model=CompanyPublic)
def update_company(
    company_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    company_in: CompanyUpdate,
) -> CompanyPublic:
    return service.update_company(
        session=session,
        operator=current_user,
        company_id=company_id,
        company_in=company_in,
    )


@router.delete("/{company_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_company(
    company_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: CompanyCommand,
) -> None:
    service.delete_company(
        session=session,
        operator=current_user,
        company_id=company_id,
        command_in=command_in,
    )


@router.post("/{company_id}/deactivate", response_model=CompanyPublic)
def deactivate_company(
    company_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: CompanyCommand,
) -> CompanyPublic:
    return service.set_company_active(
        session=session,
        operator=current_user,
        company_id=company_id,
        command_in=command_in,
        is_active=False,
    )


@router.post("/{company_id}/reactivate", response_model=CompanyPublic)
def reactivate_company(
    company_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: CompanyCommand,
) -> CompanyPublic:
    return service.set_company_active(
        session=session,
        operator=current_user,
        company_id=company_id,
        command_in=command_in,
        is_active=True,
    )


@router.post("/{company_id}/code", response_model=CompanyPublic)
def correct_company_code(
    company_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    correction_in: CompanyCodeCorrection,
) -> CompanyPublic:
    return service.correct_company_code(
        session=session,
        operator=current_user,
        company_id=company_id,
        correction_in=correction_in,
    )
