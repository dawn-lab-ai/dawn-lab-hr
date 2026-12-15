import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.administrative import department_service
from app.administrative.schemas import (
    DepartmentCodeCorrection,
    DepartmentCodeLookup,
    DepartmentCommand,
    DepartmentCreate,
    DepartmentManagerUpdate,
    DepartmentParentUpdate,
    DepartmentPublic,
    DepartmentsPublic,
    DepartmentUpdate,
)
from app.api.deps import CurrentUser, SessionDep

router = APIRouter(prefix="/administrative/departments", tags=["administrative"])


@router.post("/", response_model=DepartmentPublic, status_code=status.HTTP_201_CREATED)
def create_department(
    *, session: SessionDep, current_user: CurrentUser, department_in: DepartmentCreate
) -> DepartmentPublic:
    return department_service.create_department(
        session=session, operator=current_user, department_in=department_in
    )


@router.get("/", response_model=DepartmentsPublic)
def read_departments(
    company_id: uuid.UUID, session: SessionDep, current_user: CurrentUser
) -> DepartmentsPublic:
    return department_service.list_departments(
        session=session, operator=current_user, company_id=company_id
    )


@router.get("/resolve/", response_model=DepartmentPublic)
def read_department_by_code(
    session: SessionDep,
    current_user: CurrentUser,
    lookup: Annotated[DepartmentCodeLookup, Query()],
) -> DepartmentPublic:
    return department_service.get_department_by_code(
        session=session,
        operator=current_user,
        company_id=lookup.company_id,
        code=lookup.code,
    )


@router.get("/{department_id}", response_model=DepartmentPublic)
def read_department(
    department_id: uuid.UUID, session: SessionDep, current_user: CurrentUser
) -> DepartmentPublic:
    return department_service.get_department(
        session=session, operator=current_user, department_id=department_id
    )


@router.patch("/{department_id}", response_model=DepartmentPublic)
def update_department(
    department_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    department_in: DepartmentUpdate,
) -> DepartmentPublic:
    return department_service.update_department(
        session=session,
        operator=current_user,
        department_id=department_id,
        department_in=department_in,
    )


@router.post("/{department_id}/code", response_model=DepartmentPublic)
def correct_department_code(
    department_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    correction_in: DepartmentCodeCorrection,
) -> DepartmentPublic:
    return department_service.correct_department_code(
        session=session,
        operator=current_user,
        department_id=department_id,
        correction_in=correction_in,
    )


@router.post("/{department_id}/parent", response_model=DepartmentPublic)
def move_department(
    department_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    parent_in: DepartmentParentUpdate,
) -> DepartmentPublic:
    return department_service.move_department(
        session=session,
        operator=current_user,
        department_id=department_id,
        parent_in=parent_in,
    )


@router.post("/{department_id}/manager", response_model=DepartmentPublic)
def set_department_manager(
    department_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    manager_in: DepartmentManagerUpdate,
) -> DepartmentPublic:
    return department_service.set_department_manager(
        session=session,
        operator=current_user,
        department_id=department_id,
        manager_in=manager_in,
    )


@router.post("/{department_id}/deactivate", response_model=DepartmentPublic)
def deactivate_department(
    department_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: DepartmentCommand,
) -> DepartmentPublic:
    return department_service.set_department_active(
        session=session,
        operator=current_user,
        department_id=department_id,
        command_in=command_in,
        is_active=False,
    )


@router.post("/{department_id}/reactivate", response_model=DepartmentPublic)
def reactivate_department(
    department_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: DepartmentCommand,
) -> DepartmentPublic:
    return department_service.set_department_active(
        session=session,
        operator=current_user,
        department_id=department_id,
        command_in=command_in,
        is_active=True,
    )


@router.delete("/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(
    department_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: DepartmentCommand,
) -> None:
    department_service.delete_department(
        session=session,
        operator=current_user,
        department_id=department_id,
        command_in=command_in,
    )
