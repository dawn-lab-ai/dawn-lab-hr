import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, SessionDep
from app.employees import service
from app.employees.schemas import (
    EmployeeCodeCorrection,
    EmployeeCommand,
    EmployeeCostMigrationCommand,
    EmployeeCreate,
    EmployeeDateCorrection,
    EmployeePublic,
    EmployeeQuery,
    EmployeeRehireCommand,
    EmployeeSnapshotCorrection,
    EmployeesPublic,
    EmployeeTerminateCommand,
    EmployeeTransferCommand,
    EmployeeUpdate,
)

router = APIRouter(prefix="/employees", tags=["employees"])


@router.post("/", response_model=EmployeePublic, status_code=status.HTTP_201_CREATED)
def onboard_employee(
    *, session: SessionDep, current_user: CurrentUser, employee_in: EmployeeCreate
) -> EmployeePublic:
    return service.onboard_employee(
        session=session, operator=current_user, employee_in=employee_in
    )


@router.get("/", response_model=EmployeesPublic)
def read_employees(
    session: SessionDep,
    current_user: CurrentUser,
    query: Annotated[EmployeeQuery, Query()],
) -> EmployeesPublic:
    return service.list_employees(session=session, operator=current_user, query=query)


@router.post("/batch-cost-assignment", response_model=EmployeesPublic)
def migrate_employee_cost_assignments(
    *,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: EmployeeCostMigrationCommand,
) -> EmployeesPublic:
    return service.migrate_employee_cost_assignments(
        session=session, operator=current_user, command_in=command_in
    )


@router.patch("/{employee_id}", response_model=EmployeePublic)
def update_employee(
    employee_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    employee_in: EmployeeUpdate,
) -> EmployeePublic:
    return service.update_employee(
        session=session,
        operator=current_user,
        employee_id=employee_id,
        employee_in=employee_in,
    )


@router.post("/{employee_id}/confirm", response_model=EmployeePublic)
def confirm_employee(
    employee_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: EmployeeCommand,
) -> EmployeePublic:
    return service.confirm_employee(
        session=session,
        operator=current_user,
        employee_id=employee_id,
        command_in=command_in,
    )


@router.post("/{employee_id}/terminate", response_model=EmployeePublic)
def terminate_employee(
    employee_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: EmployeeTerminateCommand,
) -> EmployeePublic:
    return service.terminate_employee(
        session=session,
        operator=current_user,
        employee_id=employee_id,
        command_in=command_in,
    )


@router.post("/{employee_id}/rehire", response_model=EmployeePublic)
def rehire_employee(
    employee_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: EmployeeRehireCommand,
) -> EmployeePublic:
    return service.rehire_employee(
        session=session,
        operator=current_user,
        employee_id=employee_id,
        command_in=command_in,
    )


@router.post("/{employee_id}/correct-code", response_model=EmployeePublic)
def correct_employee_code(
    employee_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    correction_in: EmployeeCodeCorrection,
) -> EmployeePublic:
    return service.correct_employee_code(
        session=session,
        operator=current_user,
        employee_id=employee_id,
        correction_in=correction_in,
    )


@router.post("/{employee_id}/correct-dates", response_model=EmployeePublic)
def correct_employee_dates(
    employee_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    correction_in: EmployeeDateCorrection,
) -> EmployeePublic:
    return service.correct_employee_dates(
        session=session,
        operator=current_user,
        employee_id=employee_id,
        correction_in=correction_in,
    )


@router.post("/{employee_id}/correct-snapshot", response_model=EmployeePublic)
def correct_employee_snapshot(
    employee_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    correction_in: EmployeeSnapshotCorrection,
) -> EmployeePublic:
    return service.correct_employee_snapshot(
        session=session,
        operator=current_user,
        employee_id=employee_id,
        correction_in=correction_in,
    )


@router.post("/{employee_id}/transfer", response_model=EmployeePublic)
def transfer_employee(
    employee_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: EmployeeTransferCommand,
) -> EmployeePublic:
    return service.transfer_employee(
        session=session,
        operator=current_user,
        employee_id=employee_id,
        command_in=command_in,
    )


@router.get("/{employee_id}", response_model=EmployeePublic)
def read_employee(
    employee_id: uuid.UUID, session: SessionDep, current_user: CurrentUser
) -> EmployeePublic:
    return service.get_employee(
        session=session, operator=current_user, employee_id=employee_id
    )


@router.delete("/{employee_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_employee(
    employee_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: EmployeeCommand,
) -> None:
    service.delete_employee(
        session=session,
        operator=current_user,
        employee_id=employee_id,
        command_in=command_in,
    )
