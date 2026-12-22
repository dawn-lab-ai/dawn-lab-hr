"""Cost center read-only contract for downstream modules.

The cost-center module owns cost center current state. Downstream modules
reach that state only through these functions: they receive the caller's
session, never commit, never write, and never expose ORM entities,
repositories, or other internal domain objects. The contract returns current
relations only; it carries no amounts, budgets, statistical calibers, or
downstream wide tables.

Reads along existing references (a center's current parent, the current
descendant expansion) include deactivated centers on purpose and return
``is_active`` so the caller decides what to filter. Cross-company cost
attribution is expressed by ``company_id`` on every center view; the contract
never derives data permissions from the cost hierarchy.
"""

import uuid
from collections.abc import Iterable
from functools import cmp_to_key

from sqlmodel import Session, SQLModel, col, select

from app.administrative.codes import compare_natural_codes
from app.cost_centers.models import CostCenter


class CostCenterView(SQLModel):
    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name: str
    parent_id: uuid.UUID | None
    is_active: bool


def _cost_center_view(cost_center: CostCenter) -> CostCenterView:
    return CostCenterView(
        id=cost_center.id,
        company_id=cost_center.company_id,
        code=cost_center.code,
        name=cost_center.name,
        parent_id=cost_center.parent_id,
        is_active=cost_center.is_active,
    )


def _compare_siblings(left: CostCenter, right: CostCenter) -> int:
    """Order siblings like the module's own tree listing."""
    if left.sort_order != right.sort_order:
        return -1 if left.sort_order < right.sort_order else 1
    comparison = compare_natural_codes(left.code_key, right.code_key)
    if comparison != 0:
        return comparison
    return (left.id.hex > right.id.hex) - (left.id.hex < right.id.hex)


def get_cost_center_view(
    *, session: Session, cost_center_id: uuid.UUID
) -> CostCenterView | None:
    """Read one cost center's current view by internal identity."""
    cost_center = session.get(CostCenter, cost_center_id)
    if cost_center is None:
        return None
    return _cost_center_view(cost_center)


def get_cost_center_views(
    *, session: Session, cost_center_ids: Iterable[uuid.UUID]
) -> dict[uuid.UUID, CostCenterView]:
    """Batch-read cost centers by internal identity, including deactivated ones.

    The result maps every found internal identity to its current view,
    following the input order without duplicates. Unknown identities are
    absent rather than errors, so callers can resolve mixed references.
    """
    ordered_ids = list(dict.fromkeys(cost_center_ids))
    if not ordered_ids:
        return {}
    cost_centers = session.exec(
        select(CostCenter).where(col(CostCenter.id).in_(ordered_ids))
    ).all()
    found = {
        cost_center.id: _cost_center_view(cost_center) for cost_center in cost_centers
    }
    return {
        identifier: found[identifier]
        for identifier in ordered_ids
        if identifier in found
    }


def get_cost_center_parent(
    *, session: Session, cost_center_id: uuid.UUID
) -> CostCenterView | None:
    """Read the current parent of a cost center.

    Returns ``None`` when the center is a top-level center. A missing center
    also yields ``None``; callers that must distinguish the two read the
    center itself with :func:`get_cost_center_view` first. The parent is
    returned regardless of its own active state.
    """
    cost_center = session.get(CostCenter, cost_center_id)
    if cost_center is None or cost_center.parent_id is None:
        return None
    return get_cost_center_view(session=session, cost_center_id=cost_center.parent_id)


def expand_cost_center_descendants(
    *, session: Session, cost_center_id: uuid.UUID
) -> list[CostCenterView]:
    """Expand the current descendant tree below one cost center.

    The expansion follows the current parent relations within the same
    company: breadth-first, with siblings ordered by explicit sort order and
    then by natural code order, mirroring the module's tree listing.
    Deactivated centers stay in the current tree and are returned with their
    status. A missing center or a leaf yields an empty list.
    """
    cost_center = session.get(CostCenter, cost_center_id)
    if cost_center is None:
        return []
    cost_centers = session.exec(
        select(CostCenter).where(CostCenter.company_id == cost_center.company_id)
    ).all()
    children: dict[uuid.UUID | None, list[CostCenter]] = {}
    for candidate in cost_centers:
        children.setdefault(candidate.parent_id, []).append(candidate)

    ordered: list[CostCenterView] = []
    queue = sorted(children.get(cost_center.id, []), key=cmp_to_key(_compare_siblings))
    while queue:
        current = queue.pop(0)
        ordered.append(_cost_center_view(current))
        queue.extend(
            sorted(children.get(current.id, []), key=cmp_to_key(_compare_siblings))
        )
    return ordered
