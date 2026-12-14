import uuid
from functools import cmp_to_key

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.administrative.authorization import (
    AdministrativeAction,
    AdministrativeContext,
    AdministrativeResource,
    authorize,
)
from app.administrative.codes import (
    code_comparison_key,
    compare_natural_codes,
    normalize_code,
)
from app.administrative.service import (
    get_company,
    require_active_company_for_assignment,
)
from app.core.db import has_integrity_constraint, has_sqlstate
from app.models import User
from app.positions.models import Position, PositionCodeReservation
from app.positions.schemas import (
    PositionCodeCorrection,
    PositionCommand,
    PositionCreate,
    PositionPublic,
    PositionsPublic,
    PositionUpdate,
)


class PositionCodeConflict(Exception):
    pass


class PositionNotFound(Exception):
    pass


class PositionVersionConflict(Exception):
    pass


class PositionDeleteProtected(Exception):
    pass


_CODE_CONSTRAINTS = {
    "position_company_code_unique",
    "position_code_reservation_pkey",
}


def _get_position_for_update(*, session: Session, position_id: uuid.UUID) -> Position:
    position = session.exec(
        select(Position)
        .where(Position.id == position_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()
    if position is None:
        raise PositionNotFound
    return position


def get_position_for_assignment(
    *, session: Session, position_id: uuid.UUID
) -> PositionPublic:
    """Lock and return a position in the caller's assignment transaction."""
    position = _get_position_for_update(session=session, position_id=position_id)
    return PositionPublic.model_validate(position)


def create_position(
    *, session: Session, operator: User, position_in: PositionCreate
) -> PositionPublic:
    authorize(
        operator=operator,
        resource=AdministrativeResource.POSITION,
        action=AdministrativeAction.CREATE,
        context=AdministrativeContext(company_id=position_in.company_id),
    )
    require_active_company_for_assignment(
        session=session, company_id=position_in.company_id
    )
    code = normalize_code(position_in.code)
    code_key = code_comparison_key(code)
    reservation_key = (position_in.company_id, code_key)
    if session.get(PositionCodeReservation, reservation_key) is not None:
        raise PositionCodeConflict

    position = Position(
        company_id=position_in.company_id,
        code=code,
        code_key=code_key,
        name=position_in.name,
    )
    try:
        session.add(
            PositionCodeReservation(
                company_id=position_in.company_id, code_key=code_key
            )
        )
        session.add(position)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if has_integrity_constraint(error, _CODE_CONSTRAINTS):
            raise PositionCodeConflict
        raise
    except Exception:
        session.rollback()
        raise
    session.refresh(position)
    return PositionPublic.model_validate(position)


def _compare_positions(left: Position, right: Position) -> int:
    comparison = compare_natural_codes(left.code_key, right.code_key)
    if comparison != 0:
        return comparison
    return (left.id.hex > right.id.hex) - (left.id.hex < right.id.hex)


def list_positions(
    *, session: Session, operator: User, company_id: uuid.UUID
) -> PositionsPublic:
    get_company(session=session, operator=operator, company_id=company_id)
    authorize(
        operator=operator,
        resource=AdministrativeResource.POSITION,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(company_id=company_id),
    )
    positions = session.exec(
        select(Position).where(Position.company_id == company_id)
    ).all()
    positions = sorted(positions, key=cmp_to_key(_compare_positions))
    data = [PositionPublic.model_validate(position) for position in positions]
    return PositionsPublic(data=data, count=len(data))


def get_position(
    *, session: Session, operator: User, position_id: uuid.UUID
) -> PositionPublic:
    position = session.get(Position, position_id)
    if position is None:
        raise PositionNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.POSITION,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(company_id=position.company_id),
    )
    return PositionPublic.model_validate(position)


def get_position_by_code(
    *, session: Session, operator: User, company_id: uuid.UUID, code: str
) -> PositionPublic:
    authorize(
        operator=operator,
        resource=AdministrativeResource.POSITION,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(company_id=company_id),
    )
    position = session.exec(
        select(Position).where(
            Position.company_id == company_id,
            Position.code_key == code_comparison_key(code),
        )
    ).one_or_none()
    if position is None:
        raise PositionNotFound
    return PositionPublic.model_validate(position)


def correct_position_code(
    *,
    session: Session,
    operator: User,
    position_id: uuid.UUID,
    correction_in: PositionCodeCorrection,
) -> PositionPublic:
    position = _get_position_for_update(session=session, position_id=position_id)
    authorize(
        operator=operator,
        resource=AdministrativeResource.POSITION,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=position.company_id),
    )
    if position.version != correction_in.version:
        raise PositionVersionConflict

    code = normalize_code(correction_in.code)
    code_key = code_comparison_key(code)
    if code_key != position.code_key:
        reservation_key = (position.company_id, code_key)
        if session.get(PositionCodeReservation, reservation_key) is not None:
            raise PositionCodeConflict
        session.add(
            PositionCodeReservation(company_id=position.company_id, code_key=code_key)
        )
    position.code = code
    position.code_key = code_key
    position.version += 1
    try:
        session.add(position)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if has_integrity_constraint(error, _CODE_CONSTRAINTS):
            raise PositionCodeConflict
        raise
    except Exception:
        session.rollback()
        raise
    session.refresh(position)
    return PositionPublic.model_validate(position)


def update_position(
    *,
    session: Session,
    operator: User,
    position_id: uuid.UUID,
    position_in: PositionUpdate,
) -> PositionPublic:
    position = _get_position_for_update(session=session, position_id=position_id)
    authorize(
        operator=operator,
        resource=AdministrativeResource.POSITION,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=position.company_id),
    )
    if position.version != position_in.version:
        raise PositionVersionConflict
    position.name = position_in.name
    position.version += 1
    try:
        session.add(position)
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(position)
    return PositionPublic.model_validate(position)


def set_position_active(
    *,
    session: Session,
    operator: User,
    position_id: uuid.UUID,
    command_in: PositionCommand,
    is_active: bool,
) -> PositionPublic:
    position = _get_position_for_update(session=session, position_id=position_id)
    authorize(
        operator=operator,
        resource=AdministrativeResource.POSITION,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=position.company_id),
    )
    if position.version != command_in.version:
        raise PositionVersionConflict
    position.is_active = is_active
    position.version += 1
    try:
        session.add(position)
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(position)
    return PositionPublic.model_validate(position)


def delete_position(
    *,
    session: Session,
    operator: User,
    position_id: uuid.UUID,
    command_in: PositionCommand,
) -> None:
    position = _get_position_for_update(session=session, position_id=position_id)
    authorize(
        operator=operator,
        resource=AdministrativeResource.POSITION,
        action=AdministrativeAction.DELETE,
        context=AdministrativeContext(company_id=position.company_id),
    )
    if position.version != command_in.version:
        raise PositionVersionConflict
    try:
        session.delete(position)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if has_sqlstate(error, "23503") or has_sqlstate(error, "23001"):
            raise PositionDeleteProtected
        raise
    except Exception:
        session.rollback()
        raise
