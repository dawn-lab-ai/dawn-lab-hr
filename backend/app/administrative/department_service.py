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
from app.administrative.models import (
    Company,
    Department,
    DepartmentCodeReservation,
)
from app.administrative.schemas import (
    DepartmentCodeCorrection,
    DepartmentCommand,
    DepartmentCreate,
    DepartmentManagerUpdate,
    DepartmentParentUpdate,
    DepartmentPublic,
    DepartmentsPublic,
    DepartmentUpdate,
)
from app.administrative.service import (
    CompanyNotFound,
    require_active_company_for_assignment,
)
from app.core.db import has_integrity_constraint, has_sqlstate
from app.employees.responsibilities import (
    EmployeeResponsibilityConflict,
    get_employee_responsibility,
    lock_employee_responsibility,
    validate_employee_responsibility_company,
)
from app.models import User


class DepartmentCodeConflict(Exception):
    pass


class DepartmentNotFound(Exception):
    pass


class DepartmentVersionConflict(Exception):
    pass


class DepartmentDeleteProtected(Exception):
    pass


class DepartmentParentNotFound(Exception):
    pass


class DepartmentParentInactive(Exception):
    pass


class DepartmentCompanyMismatch(Exception):
    pass


class DepartmentCycle(Exception):
    pass


_CODE_CONSTRAINTS = {
    "department_company_code_unique",
    "department_code_reservation_pkey",
}


def _department_public(*, session: Session, department: Department) -> DepartmentPublic:
    manager = None
    if department.manager_id is not None:
        manager = get_employee_responsibility(
            session=session, employee_id=department.manager_id
        )
    return DepartmentPublic(
        id=department.id,
        company_id=department.company_id,
        code=department.code,
        name=department.name,
        parent_id=department.parent_id,
        manager_id=department.manager_id,
        manager=manager,
        sort_order=department.sort_order,
        is_active=department.is_active,
        version=department.version,
    )


def _lock_company(*, session: Session, company_id: uuid.UUID) -> Company:
    company = session.exec(
        select(Company).where(Company.id == company_id).with_for_update()
    ).one_or_none()
    if company is None:
        raise CompanyNotFound
    return company


def _get_department_for_update(
    *, session: Session, department_id: uuid.UUID
) -> Department:
    department = session.exec(
        select(Department)
        .where(Department.id == department_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()
    if department is None:
        raise DepartmentNotFound
    return department


def get_department_for_assignment(
    *, session: Session, department_id: uuid.UUID
) -> DepartmentPublic:
    """Lock and return a department in the caller's assignment transaction."""
    department = _get_department_for_update(
        session=session, department_id=department_id
    )
    return _department_public(session=session, department=department)


def _lock_department_for_command(
    *,
    session: Session,
    operator: User,
    department_id: uuid.UUID,
    action: AdministrativeAction,
) -> Department:
    # Discover the graph first, then enforce the global company -> department
    # lock order. The locked read below rechecks identity and current version.
    current = session.get(Department, department_id)
    if current is None:
        raise DepartmentNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.DEPARTMENT,
        action=action,
        context=AdministrativeContext(company_id=current.company_id),
    )
    _lock_company(session=session, company_id=current.company_id)
    return _get_department_for_update(session=session, department_id=department_id)


def _get_parent_for_update(
    *,
    session: Session,
    company_id: uuid.UUID,
    parent_id: uuid.UUID,
    require_active: bool = True,
) -> Department:
    parent = session.exec(
        select(Department).where(Department.id == parent_id).with_for_update()
    ).one_or_none()
    if parent is None:
        raise DepartmentParentNotFound
    if parent.company_id != company_id:
        raise DepartmentCompanyMismatch
    if require_active and not parent.is_active:
        raise DepartmentParentInactive
    return parent


def _assert_not_department_cycle(
    *, session: Session, department: Department, proposed_parent: Department
) -> None:
    current: Department | None = proposed_parent
    visited: set[uuid.UUID] = set()
    while current is not None:
        if current.id == department.id or current.id in visited:
            raise DepartmentCycle
        visited.add(current.id)
        if current.parent_id is None:
            return
        # The company graph lock keeps this ancestor chain stable. No recursive
        # query or Python recursion is needed for arbitrarily deep valid trees.
        current = session.get(Department, current.parent_id)
        if current is not None and current.company_id != department.company_id:
            raise DepartmentCompanyMismatch


def create_department(
    *, session: Session, operator: User, department_in: DepartmentCreate
) -> DepartmentPublic:
    authorize(
        operator=operator,
        resource=AdministrativeResource.DEPARTMENT,
        action=AdministrativeAction.CREATE,
        context=AdministrativeContext(company_id=department_in.company_id),
    )
    # The company row is the transaction-scoped lock for this company's whole
    # department graph. Always acquire it before any department row lock.
    require_active_company_for_assignment(
        session=session, company_id=department_in.company_id
    )
    if department_in.parent_id is not None:
        _get_parent_for_update(
            session=session,
            company_id=department_in.company_id,
            parent_id=department_in.parent_id,
        )

    code = normalize_code(department_in.code)
    code_key = code_comparison_key(code)
    reservation_key = (department_in.company_id, code_key)
    if session.get(DepartmentCodeReservation, reservation_key) is not None:
        raise DepartmentCodeConflict

    department = Department(
        company_id=department_in.company_id,
        code=code,
        code_key=code_key,
        name=department_in.name,
        parent_id=department_in.parent_id,
        sort_order=department_in.sort_order,
    )
    try:
        session.add(
            DepartmentCodeReservation(
                company_id=department_in.company_id, code_key=code_key
            )
        )
        session.add(department)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if has_integrity_constraint(error, _CODE_CONSTRAINTS):
            raise DepartmentCodeConflict
        raise
    except Exception:
        session.rollback()
        raise
    session.refresh(department)
    return _department_public(session=session, department=department)


def get_department(
    *, session: Session, operator: User, department_id: uuid.UUID
) -> DepartmentPublic:
    department = session.get(Department, department_id)
    if department is None:
        raise DepartmentNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.DEPARTMENT,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(company_id=department.company_id),
    )
    return _department_public(session=session, department=department)


def get_department_by_code(
    *, session: Session, operator: User, company_id: uuid.UUID, code: str
) -> DepartmentPublic:
    authorize(
        operator=operator,
        resource=AdministrativeResource.DEPARTMENT,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(company_id=company_id),
    )
    department = session.exec(
        select(Department).where(
            Department.company_id == company_id,
            Department.code_key == code_comparison_key(code),
        )
    ).one_or_none()
    if department is None:
        raise DepartmentNotFound
    return _department_public(session=session, department=department)


def update_department(
    *,
    session: Session,
    operator: User,
    department_id: uuid.UUID,
    department_in: DepartmentUpdate,
) -> DepartmentPublic:
    department = _lock_department_for_command(
        session=session,
        operator=operator,
        department_id=department_id,
        action=AdministrativeAction.UPDATE,
    )
    if department.version != department_in.version:
        raise DepartmentVersionConflict
    department.name = department_in.name
    department.sort_order = department_in.sort_order
    department.version += 1
    try:
        session.add(department)
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(department)
    return _department_public(session=session, department=department)


def correct_department_code(
    *,
    session: Session,
    operator: User,
    department_id: uuid.UUID,
    correction_in: DepartmentCodeCorrection,
) -> DepartmentPublic:
    department = _lock_department_for_command(
        session=session,
        operator=operator,
        department_id=department_id,
        action=AdministrativeAction.UPDATE,
    )
    if department.version != correction_in.version:
        raise DepartmentVersionConflict

    code = normalize_code(correction_in.code)
    code_key = code_comparison_key(code)
    if code_key != department.code_key:
        reservation_key = (department.company_id, code_key)
        if session.get(DepartmentCodeReservation, reservation_key) is not None:
            raise DepartmentCodeConflict
        session.add(
            DepartmentCodeReservation(
                company_id=department.company_id, code_key=code_key
            )
        )
    department.code = code
    department.code_key = code_key
    department.version += 1
    try:
        session.add(department)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if has_integrity_constraint(error, _CODE_CONSTRAINTS):
            raise DepartmentCodeConflict
        raise
    except Exception:
        session.rollback()
        raise
    session.refresh(department)
    return _department_public(session=session, department=department)


def move_department(
    *,
    session: Session,
    operator: User,
    department_id: uuid.UUID,
    parent_in: DepartmentParentUpdate,
) -> DepartmentPublic:
    department = _lock_department_for_command(
        session=session,
        operator=operator,
        department_id=department_id,
        action=AdministrativeAction.UPDATE,
    )
    if department.version != parent_in.version:
        raise DepartmentVersionConflict

    if parent_in.parent_id != department.parent_id:
        proposed_parent: Department | None = None
        if parent_in.parent_id is not None:
            if parent_in.parent_id == department.id:
                raise DepartmentCycle
            proposed_parent = _get_parent_for_update(
                session=session,
                company_id=department.company_id,
                parent_id=parent_in.parent_id,
                require_active=False,
            )
            _assert_not_department_cycle(
                session=session,
                department=department,
                proposed_parent=proposed_parent,
            )
        # This is a new graph reference. The company row is already held by the
        # command lock, so this guard rechecks state without reversing lock order.
        require_active_company_for_assignment(
            session=session, company_id=department.company_id
        )
        if proposed_parent is not None and not proposed_parent.is_active:
            raise DepartmentParentInactive

    department.parent_id = parent_in.parent_id
    department.version += 1
    try:
        session.add(department)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if has_integrity_constraint(error, {"department_parent_not_self_check"}):
            raise DepartmentCycle
        raise
    except Exception:
        session.rollback()
        raise
    session.refresh(department)
    return _department_public(session=session, department=department)


def set_department_active(
    *,
    session: Session,
    operator: User,
    department_id: uuid.UUID,
    command_in: DepartmentCommand,
    is_active: bool,
) -> DepartmentPublic:
    department = _lock_department_for_command(
        session=session,
        operator=operator,
        department_id=department_id,
        action=AdministrativeAction.UPDATE,
    )
    if department.version != command_in.version:
        raise DepartmentVersionConflict
    department.is_active = is_active
    department.version += 1
    try:
        session.add(department)
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(department)
    return _department_public(session=session, department=department)


def set_department_manager(
    *,
    session: Session,
    operator: User,
    department_id: uuid.UUID,
    manager_in: DepartmentManagerUpdate,
) -> DepartmentPublic:
    current = session.get(Department, department_id)
    if current is None:
        raise DepartmentNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.DEPARTMENT,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=current.company_id),
    )
    if manager_in.manager_id is not None:
        validate_employee_responsibility_company(
            session=session,
            employee_id=manager_in.manager_id,
            company_id=current.company_id,
        )
    department = _lock_department_for_command(
        session=session,
        operator=operator,
        department_id=department_id,
        action=AdministrativeAction.UPDATE,
    )
    if department.version != manager_in.version:
        raise DepartmentVersionConflict
    if manager_in.manager_id is not None:
        lock_employee_responsibility(
            session=session,
            employee_id=manager_in.manager_id,
            company_id=department.company_id,
        )
    department.manager_id = manager_in.manager_id
    department.version += 1
    try:
        session.add(department)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if has_integrity_constraint(error, {"department_manager_company_fk"}) or any(
            has_sqlstate(error, state) for state in {"23503", "23001"}
        ):
            raise EmployeeResponsibilityConflict
        raise
    except Exception:
        session.rollback()
        raise
    session.refresh(department)
    return _department_public(session=session, department=department)


def delete_department(
    *,
    session: Session,
    operator: User,
    department_id: uuid.UUID,
    command_in: DepartmentCommand,
) -> None:
    department = _lock_department_for_command(
        session=session,
        operator=operator,
        department_id=department_id,
        action=AdministrativeAction.DELETE,
    )
    if department.version != command_in.version:
        raise DepartmentVersionConflict
    direct_child = session.exec(
        select(Department.id).where(Department.parent_id == department.id)
    ).first()
    if direct_child is not None:
        raise DepartmentDeleteProtected
    try:
        session.delete(department)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        # In a delete transaction every FK rejection represents an inbound
        # protected reference. Other integrity failures remain unexpected.
        if has_sqlstate(error, "23503") or has_sqlstate(error, "23001"):
            raise DepartmentDeleteProtected
        raise
    except Exception:
        session.rollback()
        raise


def _compare_departments(left: Department, right: Department) -> int:
    if left.sort_order != right.sort_order:
        return -1 if left.sort_order < right.sort_order else 1
    comparison = compare_natural_codes(left.code_key, right.code_key)
    if comparison != 0:
        return comparison
    return (left.id.hex > right.id.hex) - (left.id.hex < right.id.hex)


def get_department_subtree_ids(
    *, session: Session, operator: User, department_id: uuid.UUID
) -> set[uuid.UUID]:
    department = get_department(
        session=session, operator=operator, department_id=department_id
    )
    departments = session.exec(
        select(Department.id, Department.parent_id).where(
            Department.company_id == department.company_id
        )
    ).all()
    children: dict[uuid.UUID | None, list[uuid.UUID]] = {}
    for candidate_id, parent_id in departments:
        children.setdefault(parent_id, []).append(candidate_id)

    subtree_ids: set[uuid.UUID] = set()
    pending = [department.id]
    while pending:
        current_id = pending.pop()
        if current_id in subtree_ids:
            continue
        subtree_ids.add(current_id)
        pending.extend(children.get(current_id, []))
    return subtree_ids


def list_departments(
    *, session: Session, operator: User, company_id: uuid.UUID
) -> DepartmentsPublic:
    authorize(
        operator=operator,
        resource=AdministrativeResource.DEPARTMENT,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(company_id=company_id),
    )
    if session.get(Company, company_id) is None:
        raise CompanyNotFound
    departments = session.exec(
        select(Department).where(Department.company_id == company_id)
    ).all()
    children: dict[uuid.UUID | None, list[Department]] = {}
    for department in departments:
        children.setdefault(department.parent_id, []).append(department)
    for siblings in children.values():
        siblings.sort(key=cmp_to_key(_compare_departments))

    ordered: list[Department] = []
    pending = list(reversed(children.get(None, [])))
    while pending:
        department = pending.pop()
        ordered.append(department)
        pending.extend(reversed(children.get(department.id, [])))
    data = [
        _department_public(session=session, department=department)
        for department in ordered
    ]
    return DepartmentsPublic(data=data, count=len(data))
