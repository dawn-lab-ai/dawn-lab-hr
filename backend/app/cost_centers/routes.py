import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, SessionDep
from app.cost_centers import service as cost_center_service
from app.cost_centers.schemas import (
    CostCenterCodeCorrection,
    CostCenterCodeLookup,
    CostCenterCommand,
    CostCenterCreate,
    CostCenterManagerUpdate,
    CostCenterMigrateDeleteCommand,
    CostCenterParentUpdate,
    CostCenterPublic,
    CostCentersPublic,
    CostCenterUpdate,
)

router = APIRouter(prefix="/cost-centers", tags=["cost_centers"])


@router.post("/", response_model=CostCenterPublic, status_code=status.HTTP_201_CREATED)
def create_cost_center(
    *, session: SessionDep, current_user: CurrentUser, cost_center_in: CostCenterCreate
) -> CostCenterPublic:
    return cost_center_service.create_cost_center(
        session=session, operator=current_user, cost_center_in=cost_center_in
    )


@router.get("/", response_model=CostCentersPublic)
def read_cost_centers(
    company_id: uuid.UUID, session: SessionDep, current_user: CurrentUser
) -> CostCentersPublic:
    return cost_center_service.list_cost_centers(
        session=session, operator=current_user, company_id=company_id
    )


@router.get("/resolve/", response_model=CostCenterPublic)
def read_cost_center_by_code(
    session: SessionDep,
    current_user: CurrentUser,
    lookup: Annotated[CostCenterCodeLookup, Query()],
) -> CostCenterPublic:
    return cost_center_service.get_cost_center_by_code(
        session=session,
        operator=current_user,
        company_id=lookup.company_id,
        code=lookup.code,
    )


@router.get("/{cost_center_id}", response_model=CostCenterPublic)
def read_cost_center(
    cost_center_id: uuid.UUID, session: SessionDep, current_user: CurrentUser
) -> CostCenterPublic:
    return cost_center_service.get_cost_center(
        session=session, operator=current_user, cost_center_id=cost_center_id
    )


@router.patch("/{cost_center_id}", response_model=CostCenterPublic)
def update_cost_center(
    cost_center_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    cost_center_in: CostCenterUpdate,
) -> CostCenterPublic:
    return cost_center_service.update_cost_center(
        session=session,
        operator=current_user,
        cost_center_id=cost_center_id,
        cost_center_in=cost_center_in,
    )


@router.post("/{cost_center_id}/code", response_model=CostCenterPublic)
def correct_cost_center_code(
    cost_center_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    correction_in: CostCenterCodeCorrection,
) -> CostCenterPublic:
    return cost_center_service.correct_cost_center_code(
        session=session,
        operator=current_user,
        cost_center_id=cost_center_id,
        correction_in=correction_in,
    )


@router.post("/{cost_center_id}/parent", response_model=CostCenterPublic)
def move_cost_center(
    cost_center_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    parent_in: CostCenterParentUpdate,
) -> CostCenterPublic:
    return cost_center_service.move_cost_center(
        session=session,
        operator=current_user,
        cost_center_id=cost_center_id,
        parent_in=parent_in,
    )


@router.post("/{cost_center_id}/manager", response_model=CostCenterPublic)
def set_cost_center_manager(
    cost_center_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    manager_in: CostCenterManagerUpdate,
) -> CostCenterPublic:
    return cost_center_service.set_cost_center_manager(
        session=session,
        operator=current_user,
        cost_center_id=cost_center_id,
        manager_in=manager_in,
    )


@router.post("/{cost_center_id}/deactivate", response_model=CostCenterPublic)
def deactivate_cost_center(
    cost_center_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: CostCenterCommand,
) -> CostCenterPublic:
    return cost_center_service.set_cost_center_active(
        session=session,
        operator=current_user,
        cost_center_id=cost_center_id,
        command_in=command_in,
        is_active=False,
    )


@router.post("/{cost_center_id}/reactivate", response_model=CostCenterPublic)
def reactivate_cost_center(
    cost_center_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: CostCenterCommand,
) -> CostCenterPublic:
    return cost_center_service.set_cost_center_active(
        session=session,
        operator=current_user,
        cost_center_id=cost_center_id,
        command_in=command_in,
        is_active=True,
    )


@router.delete("/{cost_center_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_cost_center(
    cost_center_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: CostCenterCommand,
) -> None:
    cost_center_service.delete_cost_center(
        session=session,
        operator=current_user,
        cost_center_id=cost_center_id,
        command_in=command_in,
    )


@router.post(
    "/{cost_center_id}/migrate-and-delete", status_code=status.HTTP_204_NO_CONTENT
)
def migrate_and_delete_cost_center(
    cost_center_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: CostCenterMigrateDeleteCommand,
) -> None:
    cost_center_service.migrate_and_delete_cost_center(
        session=session,
        operator=current_user,
        cost_center_id=cost_center_id,
        command_in=command_in,
    )
