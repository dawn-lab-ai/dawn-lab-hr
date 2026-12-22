"""Employee read-only contract for downstream modules.

The employee module owns employee current state, including the frozen
termination snapshot of a terminated employee. Downstream modules reach that
state only through these functions: they receive the caller's session, never
commit, never write, and never expose ORM entities, repositories, or other
internal domain objects.

Code matching resolves a current employee code to the internal identity by
exact comparison-key equality, following the group-wide code semantics
(Unicode whitespace trimmed, NFC normalization, locale-independent
casefolding). Old codes stay permanently reserved but never resolve; there is
no prefix, substring, fuzzy, or historical-code matching.

Current-view reads always include the administrative attribution (company,
department, position), the direct supervisor, and the cost attribution with
their display values and states. A terminated employee reads back the frozen
termination snapshot; after re-onboarding the same internal identity reads
back the new current values. The contract offers no point-in-time or
historical-month reconstruction, and no amounts, budgets, or statistical
calibers.
"""

import uuid
from collections.abc import Iterable
from datetime import date

from sqlmodel import Session, SQLModel, col, select

from app.administrative.codes import code_comparison_key
from app.administrative.contract import (
    CompanyView,
    DepartmentView,
    get_company_views,
    get_department_views,
)
from app.cost_centers.contract import get_cost_center_views
from app.employees.models import Employee, EmployeeStatus
from app.positions.contract import PositionView, get_position_views


class EmployeeSupervisorView(SQLModel):
    id: uuid.UUID
    code: str
    name: str
    status: EmployeeStatus


class EmployeeCostCenterView(SQLModel):
    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name: str
    is_active: bool


class EmployeeView(SQLModel):
    id: uuid.UUID
    code: str
    name: str
    status: EmployeeStatus
    hire_date: date
    termination_date: date | None
    company: CompanyView
    department: DepartmentView
    position: PositionView
    supervisor: EmployeeSupervisorView | None
    cost_center: EmployeeCostCenterView | None


def find_employee_id_by_code(*, session: Session, code: str) -> uuid.UUID | None:
    """Resolve the internal identity behind one current employee code.

    The query is an exact comparison-key match against the current code only:
    equivalent Unicode forms and case differences resolve to the same
    employee, while old codes, prefixes, substrings, and fuzzy variants never
    resolve. Permanently reserved codes without a current owner resolve to
    nothing.
    """
    return session.exec(
        select(Employee.id).where(Employee.code_key == code_comparison_key(code))
    ).first()


def get_employee_view(
    *, session: Session, employee_id: uuid.UUID
) -> EmployeeView | None:
    """Read one employee's current view by internal identity."""
    views = get_employee_views(session=session, employee_ids=[employee_id])
    return views.get(employee_id)


def get_employee_views(
    *, session: Session, employee_ids: Iterable[uuid.UUID]
) -> dict[uuid.UUID, EmployeeView]:
    """Batch-read employees by internal identity.

    The result maps every found internal identity to its current view,
    following the input order without duplicates. Terminated employees are
    included and carry their frozen termination snapshot; deactivated
    references (company, department, position, cost center) stay visible with
    their status. Unknown identities are absent rather than errors, so
    callers can resolve mixed references.
    """
    ordered_ids = list(dict.fromkeys(employee_ids))
    if not ordered_ids:
        return {}
    employees = session.exec(
        select(Employee).where(col(Employee.id).in_(ordered_ids))
    ).all()
    found = {employee.id: employee for employee in employees}

    companies = get_company_views(
        session=session, company_ids={employee.company_id for employee in employees}
    )
    departments = get_department_views(
        session=session,
        department_ids={employee.department_id for employee in employees},
    )
    positions = get_position_views(
        session=session, position_ids={employee.position_id for employee in employees}
    )
    cost_centers = get_cost_center_views(
        session=session,
        cost_center_ids={
            employee.cost_center_id
            for employee in employees
            if employee.cost_center_id is not None
        },
    )
    supervisors = _get_supervisor_views(
        session=session,
        supervisor_ids={
            employee.supervisor_id
            for employee in employees
            if employee.supervisor_id is not None
        },
    )

    views: dict[uuid.UUID, EmployeeView] = {}
    for identifier in ordered_ids:
        employee = found.get(identifier)
        if employee is None:
            continue
        supervisor = None
        if employee.supervisor_id is not None:
            supervisor = supervisors[employee.supervisor_id]
        cost_center = None
        if employee.cost_center_id is not None:
            cost_center_view = cost_centers[employee.cost_center_id]
            cost_center = EmployeeCostCenterView(
                id=cost_center_view.id,
                company_id=cost_center_view.company_id,
                code=cost_center_view.code,
                name=cost_center_view.name,
                is_active=cost_center_view.is_active,
            )
        views[identifier] = EmployeeView(
            id=employee.id,
            code=employee.code,
            name=employee.name,
            status=employee.status,
            hire_date=employee.hire_date,
            termination_date=employee.termination_date,
            company=companies[employee.company_id],
            department=departments[employee.department_id],
            position=positions[employee.position_id],
            supervisor=supervisor,
            cost_center=cost_center,
        )
    return views


def _get_supervisor_views(
    *, session: Session, supervisor_ids: set[uuid.UUID]
) -> dict[uuid.UUID, EmployeeSupervisorView]:
    """Read supervisor display values, terminated supervisors included."""
    if not supervisor_ids:
        return {}
    rows = session.exec(
        select(Employee).where(col(Employee.id).in_(supervisor_ids))
    ).all()
    return {
        row.id: EmployeeSupervisorView(
            id=row.id,
            code=row.code,
            name=row.name,
            status=row.status,
        )
        for row in rows
    }
