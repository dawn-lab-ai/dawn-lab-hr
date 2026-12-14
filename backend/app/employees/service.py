import uuid
from datetime import UTC, date, datetime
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
from app.administrative.department_service import (
    get_department,
    get_department_for_assignment,
)
from app.administrative.service import (
    get_company,
    require_active_company_for_assignment,
)
from app.core.db import has_integrity_constraint, has_sqlstate
from app.cost_centers.schemas import CostCenterPublic
from app.cost_centers.service import (
    get_cost_center,
    get_cost_center_for_assignment,
)
from app.employees.models import Employee, EmployeeCodeReservation, EmployeeStatus
from app.employees.schemas import (
    CostCenterPathNodePublic,
    EmployeeCostCenterPublic,
    EmployeeCreate,
    EmployeePublic,
    EmployeesPublic,
    EmployeeSupervisorPublic,
)
from app.models import User
from app.positions.service import get_position, get_position_for_assignment


class EmployeeNotFound(Exception):
    pass


class EmployeeCodeConflict(Exception):
    pass


class EmployeeAdministrativeCompanyMismatch(Exception):
    pass


class EmployeeDepartmentInactive(Exception):
    pass


class EmployeePositionInactive(Exception):
    pass


class EmployeeCostCenterInactive(Exception):
    pass


class EmployeeSupervisorNotFound(Exception):
    pass


class EmployeeSupervisorCompanyMismatch(Exception):
    pass


class EmployeeSupervisorNotWorking(Exception):
    pass


class EmployeeSupervisorCycle(Exception):
    pass


class EmployeeHireDateInFuture(Exception):
    pass


class EmployeeConstraintConflict(Exception):
    pass


_CODE_CONSTRAINTS = {"employee_code_unique", "employee_code_reservation_pkey"}
_ADMINISTRATIVE_CONSTRAINTS = {
    "employee_department_company_fk",
    "employee_position_company_fk",
}


def _current_date() -> date:
    """Return the application service's single processing-date clock."""
    return datetime.now(UTC).date()


def _cost_center_public(
    *, session: Session, operator: User, cost_center: CostCenterPublic
) -> EmployeeCostCenterPublic:
    path: list[CostCenterPathNodePublic] = []
    current: CostCenterPublic | None = cost_center
    while current is not None:
        path.append(
            CostCenterPathNodePublic(
                id=current.id, code=current.code, name=current.name
            )
        )
        if current.parent_id is None:
            break
        current = get_cost_center(
            session=session, operator=operator, cost_center_id=current.parent_id
        )
    path.reverse()
    return EmployeeCostCenterPublic(
        id=cost_center.id,
        company_id=cost_center.company_id,
        code=cost_center.code,
        name=cost_center.name,
        is_active=cost_center.is_active,
        path=path,
    )


def _employee_public(
    *, session: Session, operator: User, employee: Employee
) -> EmployeePublic:
    company = get_company(
        session=session, operator=operator, company_id=employee.company_id
    )
    department = get_department(
        session=session, operator=operator, department_id=employee.department_id
    )
    position = get_position(
        session=session, operator=operator, position_id=employee.position_id
    )
    supervisor = None
    if employee.supervisor_id is not None:
        supervisor_employee = session.get(Employee, employee.supervisor_id)
        if supervisor_employee is not None:
            supervisor = EmployeeSupervisorPublic(
                id=supervisor_employee.id,
                code=supervisor_employee.code,
                name=supervisor_employee.name,
                status=supervisor_employee.status,
            )
    cost_center = None
    if employee.cost_center_id is not None:
        current_cost_center = get_cost_center(
            session=session, operator=operator, cost_center_id=employee.cost_center_id
        )
        cost_center = _cost_center_public(
            session=session, operator=operator, cost_center=current_cost_center
        )
    return EmployeePublic(
        id=employee.id,
        code=employee.code,
        name=employee.name,
        gender=employee.gender,
        status=employee.status,
        hire_date=employee.hire_date,
        termination_date=employee.termination_date,
        company=company,
        department=department,
        position=position,
        supervisor=supervisor,
        cost_center=cost_center,
        version=employee.version,
    )


def get_employee(
    *, session: Session, operator: User, employee_id: uuid.UUID
) -> EmployeePublic:
    employee = session.get(Employee, employee_id)
    if employee is None:
        raise EmployeeNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.EMPLOYEE,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(company_id=employee.company_id),
    )
    return _employee_public(session=session, operator=operator, employee=employee)


def _compare_employees(left: Employee, right: Employee) -> int:
    comparison = compare_natural_codes(left.code_key, right.code_key)
    if comparison != 0:
        return comparison
    return (left.id.hex > right.id.hex) - (left.id.hex < right.id.hex)


def list_employees(*, session: Session, operator: User) -> EmployeesPublic:
    authorize(
        operator=operator,
        resource=AdministrativeResource.EMPLOYEE,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(),
    )
    employees = session.exec(select(Employee)).all()
    employees = sorted(employees, key=cmp_to_key(_compare_employees))
    data = [
        _employee_public(session=session, operator=operator, employee=employee)
        for employee in employees
    ]
    return EmployeesPublic(data=data, count=len(data))


def _validate_supervisor_for_onboarding(
    *,
    session: Session,
    supervisor_id: uuid.UUID,
    company_id: uuid.UUID,
    employee_id: uuid.UUID,
) -> None:
    preview = session.get(Employee, supervisor_id)
    if preview is None:
        raise EmployeeSupervisorNotFound
    if preview.id == employee_id:
        raise EmployeeSupervisorCycle
    # Reject a foreign supervisor before taking its row lock. Opposite company
    # onboarding requests must not wait on each other's employee rows.
    if preview.company_id != company_id:
        raise EmployeeSupervisorCompanyMismatch
    supervisor = session.exec(
        select(Employee)
        .where(Employee.id == supervisor_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()
    if supervisor is None:
        raise EmployeeSupervisorNotFound
    if supervisor.company_id != company_id:
        raise EmployeeSupervisorCompanyMismatch
    if supervisor.id == employee_id:
        raise EmployeeSupervisorCycle
    if supervisor.status not in {EmployeeStatus.PROBATION, EmployeeStatus.ACTIVE}:
        raise EmployeeSupervisorNotWorking

    current: Employee | None = supervisor
    visited: set[uuid.UUID] = set()
    while current is not None and current.status != EmployeeStatus.TERMINATED:
        if current.id == employee_id or current.id in visited:
            raise EmployeeSupervisorCycle
        visited.add(current.id)
        if current.supervisor_id is None:
            return
        current = session.get(Employee, current.supervisor_id)
        if current is None:
            raise EmployeeSupervisorNotFound
        if current.company_id != company_id:
            raise EmployeeSupervisorCompanyMismatch


def onboard_employee(
    *, session: Session, operator: User, employee_in: EmployeeCreate
) -> EmployeePublic:
    authorize(
        operator=operator,
        resource=AdministrativeResource.EMPLOYEE,
        action=AdministrativeAction.CREATE,
        context=AdministrativeContext(company_id=employee_in.company_id),
    )
    if employee_in.hire_date > _current_date():
        raise EmployeeHireDateInFuture
    cost_center_preview = None
    if employee_in.cost_center_id is not None:
        cost_center_preview = get_cost_center(
            session=session,
            operator=operator,
            cost_center_id=employee_in.cost_center_id,
        )

    company_ids = {employee_in.company_id}
    if cost_center_preview is not None:
        company_ids.add(cost_center_preview.company_id)
    for company_id in sorted(company_ids, key=lambda value: value.hex):
        require_active_company_for_assignment(session=session, company_id=company_id)

    department = get_department_for_assignment(
        session=session, department_id=employee_in.department_id
    )
    position = get_position_for_assignment(
        session=session, position_id=employee_in.position_id
    )
    if (
        department.company_id != employee_in.company_id
        or position.company_id != employee_in.company_id
    ):
        raise EmployeeAdministrativeCompanyMismatch
    if not department.is_active:
        raise EmployeeDepartmentInactive
    if not position.is_active:
        raise EmployeePositionInactive
    if employee_in.cost_center_id is not None:
        cost_center = get_cost_center_for_assignment(
            session=session, cost_center_id=employee_in.cost_center_id
        )
        if not cost_center.is_active:
            raise EmployeeCostCenterInactive

    employee_id = uuid.uuid7()
    if employee_in.supervisor_id is not None:
        _validate_supervisor_for_onboarding(
            session=session,
            supervisor_id=employee_in.supervisor_id,
            company_id=employee_in.company_id,
            employee_id=employee_id,
        )

    code = normalize_code(employee_in.code)
    code_key = code_comparison_key(code)
    if session.get(EmployeeCodeReservation, code_key) is not None:
        raise EmployeeCodeConflict

    employee = Employee(
        id=employee_id,
        code=code,
        code_key=code_key,
        name=employee_in.name,
        gender=employee_in.gender,
        status=EmployeeStatus(employee_in.status),
        hire_date=employee_in.hire_date,
        company_id=employee_in.company_id,
        department_id=department.id,
        position_id=position.id,
        supervisor_id=employee_in.supervisor_id,
        cost_center_id=employee_in.cost_center_id,
    )
    try:
        session.add(EmployeeCodeReservation(code_key=code_key))
        session.add(employee)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if has_integrity_constraint(error, _CODE_CONSTRAINTS):
            raise EmployeeCodeConflict
        if has_integrity_constraint(error, _ADMINISTRATIVE_CONSTRAINTS):
            raise EmployeeAdministrativeCompanyMismatch
        if has_integrity_constraint(error, {"employee_supervisor_not_self_check"}):
            raise EmployeeSupervisorCycle
        if any(
            has_sqlstate(error, sqlstate) for sqlstate in {"23503", "23514", "23001"}
        ):
            raise EmployeeConstraintConflict
        raise
    except Exception:
        session.rollback()
        raise
    session.refresh(employee)
    return _employee_public(session=session, operator=operator, employee=employee)
