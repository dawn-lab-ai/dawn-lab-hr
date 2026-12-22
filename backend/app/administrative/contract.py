"""Company and department read-only contract for downstream modules.

The administrative-organization module owns company and department current
state. Downstream modules reach that state only through these functions: they
receive the caller's session, never commit, never write, and never expose ORM
entities, repositories, or other internal domain objects. Every function
returns plain current views keyed by stable internal identities.

Reads along existing references (a department's current parent, the current
descendant expansion) include deactivated archives on purpose and return
``is_active`` so the caller decides what to filter. The contract never
reconstructs history: departments and companies only expose their current
values, and a corrected code leaves no resolvable alias behind.
"""

import uuid
from collections.abc import Iterable
from functools import cmp_to_key

from sqlmodel import Session, SQLModel, col, select

from app.administrative.codes import compare_natural_codes
from app.administrative.models import Company, Department


class CompanyView(SQLModel):
    id: uuid.UUID
    code: str
    name: str
    is_active: bool


class DepartmentView(SQLModel):
    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name: str
    parent_id: uuid.UUID | None
    is_active: bool


def _company_view(company: Company) -> CompanyView:
    return CompanyView(
        id=company.id,
        code=company.code,
        name=company.name,
        is_active=company.is_active,
    )


def _department_view(department: Department) -> DepartmentView:
    return DepartmentView(
        id=department.id,
        company_id=department.company_id,
        code=department.code,
        name=department.name,
        parent_id=department.parent_id,
        is_active=department.is_active,
    )


def _compare_siblings(left: Department, right: Department) -> int:
    """Order siblings like the module's own tree listing."""
    if left.sort_order != right.sort_order:
        return -1 if left.sort_order < right.sort_order else 1
    comparison = compare_natural_codes(left.code_key, right.code_key)
    if comparison != 0:
        return comparison
    return (left.id.hex > right.id.hex) - (left.id.hex < right.id.hex)


def get_company_view(*, session: Session, company_id: uuid.UUID) -> CompanyView | None:
    """Read one company's current view by internal identity."""
    company = session.get(Company, company_id)
    if company is None:
        return None
    return _company_view(company)


def get_company_views(
    *, session: Session, company_ids: Iterable[uuid.UUID]
) -> dict[uuid.UUID, CompanyView]:
    """Batch-read companies by internal identity.

    The result maps every found internal identity to its current view,
    following the input order without duplicates. Unknown identities are
    absent rather than errors, so callers can resolve mixed references.
    """
    ordered_ids = list(dict.fromkeys(company_ids))
    if not ordered_ids:
        return {}
    companies = session.exec(
        select(Company).where(col(Company.id).in_(ordered_ids))
    ).all()
    found = {company.id: _company_view(company) for company in companies}
    return {
        identifier: found[identifier]
        for identifier in ordered_ids
        if identifier in found
    }


def get_department_view(
    *, session: Session, department_id: uuid.UUID
) -> DepartmentView | None:
    """Read one department's current view by internal identity."""
    department = session.get(Department, department_id)
    if department is None:
        return None
    return _department_view(department)


def get_department_views(
    *, session: Session, department_ids: Iterable[uuid.UUID]
) -> dict[uuid.UUID, DepartmentView]:
    """Batch-read departments by internal identity, including deactivated ones."""
    ordered_ids = list(dict.fromkeys(department_ids))
    if not ordered_ids:
        return {}
    departments = session.exec(
        select(Department).where(col(Department.id).in_(ordered_ids))
    ).all()
    found = {department.id: _department_view(department) for department in departments}
    return {
        identifier: found[identifier]
        for identifier in ordered_ids
        if identifier in found
    }


def get_department_parent(
    *, session: Session, department_id: uuid.UUID
) -> DepartmentView | None:
    """Read the current parent of a department.

    Returns ``None`` when the department is a top-level department. A missing
    department also yields ``None``; callers that must distinguish the two
    read the department itself with :func:`get_department_view` first. The
    parent is returned regardless of its own active state.
    """
    department = session.get(Department, department_id)
    if department is None or department.parent_id is None:
        return None
    return get_department_view(session=session, department_id=department.parent_id)


def expand_department_descendants(
    *, session: Session, department_id: uuid.UUID
) -> list[DepartmentView]:
    """Expand the current descendant tree below one department.

    The expansion follows the current parent relations within the same
    company: breadth-first, with siblings ordered by explicit sort order and
    then by natural code order, mirroring the module's tree listing.
    Deactivated departments stay in the current tree and are returned with
    their status. A missing department or a leaf yields an empty list.
    """
    department = session.get(Department, department_id)
    if department is None:
        return []
    departments = session.exec(
        select(Department).where(Department.company_id == department.company_id)
    ).all()
    children: dict[uuid.UUID | None, list[Department]] = {}
    for candidate in departments:
        children.setdefault(candidate.parent_id, []).append(candidate)

    ordered: list[DepartmentView] = []
    queue = sorted(children.get(department.id, []), key=cmp_to_key(_compare_siblings))
    while queue:
        current = queue.pop(0)
        ordered.append(_department_view(current))
        queue.extend(
            sorted(children.get(current.id, []), key=cmp_to_key(_compare_siblings))
        )
    return ordered
