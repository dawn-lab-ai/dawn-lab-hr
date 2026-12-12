import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, SessionDep
from app.positions import service
from app.positions.schemas import (
    PositionCodeCorrection,
    PositionCodeLookup,
    PositionCommand,
    PositionCreate,
    PositionPublic,
    PositionsPublic,
    PositionUpdate,
)

router = APIRouter(prefix="/positions", tags=["positions"])


@router.post("/", response_model=PositionPublic, status_code=status.HTTP_201_CREATED)
def create_position(
    *, session: SessionDep, current_user: CurrentUser, position_in: PositionCreate
) -> PositionPublic:
    return service.create_position(
        session=session, operator=current_user, position_in=position_in
    )


@router.get("/", response_model=PositionsPublic)
def read_positions(
    company_id: uuid.UUID, session: SessionDep, current_user: CurrentUser
) -> PositionsPublic:
    return service.list_positions(
        session=session, operator=current_user, company_id=company_id
    )


@router.get("/resolve/", response_model=PositionPublic)
def read_position_by_code(
    session: SessionDep,
    current_user: CurrentUser,
    lookup: Annotated[PositionCodeLookup, Query()],
) -> PositionPublic:
    return service.get_position_by_code(
        session=session,
        operator=current_user,
        company_id=lookup.company_id,
        code=lookup.code,
    )


@router.get("/{position_id}", response_model=PositionPublic)
def read_position(
    position_id: uuid.UUID, session: SessionDep, current_user: CurrentUser
) -> PositionPublic:
    return service.get_position(
        session=session, operator=current_user, position_id=position_id
    )


@router.post("/{position_id}/code", response_model=PositionPublic)
def correct_position_code(
    position_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    correction_in: PositionCodeCorrection,
) -> PositionPublic:
    return service.correct_position_code(
        session=session,
        operator=current_user,
        position_id=position_id,
        correction_in=correction_in,
    )


@router.post("/{position_id}/deactivate", response_model=PositionPublic)
def deactivate_position(
    position_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: PositionCommand,
) -> PositionPublic:
    return service.set_position_active(
        session=session,
        operator=current_user,
        position_id=position_id,
        command_in=command_in,
        is_active=False,
    )


@router.post("/{position_id}/reactivate", response_model=PositionPublic)
def reactivate_position(
    position_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: PositionCommand,
) -> PositionPublic:
    return service.set_position_active(
        session=session,
        operator=current_user,
        position_id=position_id,
        command_in=command_in,
        is_active=True,
    )


@router.delete("/{position_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_position(
    position_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    command_in: PositionCommand,
) -> None:
    service.delete_position(
        session=session,
        operator=current_user,
        position_id=position_id,
        command_in=command_in,
    )


@router.patch("/{position_id}", response_model=PositionPublic)
def update_position(
    position_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    position_in: PositionUpdate,
) -> PositionPublic:
    return service.update_position(
        session=session,
        operator=current_user,
        position_id=position_id,
        position_in=position_in,
    )
