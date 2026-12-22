"""Position read-only contract for downstream modules.

The position module owns position current state, fixed to one company.
Downstream modules reach that state only through these functions: they receive
the caller's session, never commit, never write, and never expose ORM
entities, repositories, or other internal domain objects. Reads include
deactivated positions on purpose and return ``is_active`` so the caller
decides what to filter; the contract exposes only current values and no
history.
"""

import uuid
from collections.abc import Iterable

from sqlmodel import Session, SQLModel, col, select

from app.positions.models import Position


class PositionView(SQLModel):
    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name: str
    is_active: bool


def _position_view(position: Position) -> PositionView:
    return PositionView(
        id=position.id,
        company_id=position.company_id,
        code=position.code,
        name=position.name,
        is_active=position.is_active,
    )


def get_position_view(
    *, session: Session, position_id: uuid.UUID
) -> PositionView | None:
    """Read one position's current view by internal identity."""
    position = session.get(Position, position_id)
    if position is None:
        return None
    return _position_view(position)


def get_position_views(
    *, session: Session, position_ids: Iterable[uuid.UUID]
) -> dict[uuid.UUID, PositionView]:
    """Batch-read positions by internal identity, including deactivated ones.

    The result maps every found internal identity to its current view,
    following the input order without duplicates. Unknown identities are
    absent rather than errors, so callers can resolve mixed references.
    """
    ordered_ids = list(dict.fromkeys(position_ids))
    if not ordered_ids:
        return {}
    positions = session.exec(
        select(Position).where(col(Position.id).in_(ordered_ids))
    ).all()
    found = {position.id: _position_view(position) for position in positions}
    return {
        identifier: found[identifier]
        for identifier in ordered_ids
        if identifier in found
    }
