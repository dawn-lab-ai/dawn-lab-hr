import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime
from functools import cmp_to_key

from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlmodel import Session, col, select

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
    get_department_subtree_ids,
)
from app.administrative.models import Department
from app.administrative.service import (
    get_company,
    lock_company_for_command,
    require_active_company_for_assignment,
)
from app.core.db import has_integrity_constraint, has_sqlstate
from app.cost_centers.models import CostCenter
from app.cost_centers.schemas import CostCenterPublic
from app.cost_centers.service import (
    get_cost_center,
    get_cost_center_for_assignment,
    get_cost_center_subtree_ids,
    list_company_cost_center_ids,
)
from app.employees.models import Employee, EmployeeCodeReservation, EmployeeStatus
from app.employees.schemas import (
    CostCenterPathNodePublic,
    EmployeeCodeCorrection,
    EmployeeCommand,
    EmployeeCostCenterPublic,
    EmployeeCostMigrationCommand,
    EmployeeCreate,
    EmployeeDateCorrection,
    EmployeePublic,
    EmployeeQuery,
    EmployeeRehireCommand,
    EmployeeSnapshotCorrection,
    EmployeesPublic,
    EmployeeSupervisorPublic,
    EmployeeTerminateCommand,
    EmployeeTransferCommand,
    EmployeeUpdate,
)
from app.models import User
from app.positions.service import get_position, get_position_for_assignment


class EmployeeNotFound(Exception):
    pass


class EmployeeCodeConflict(Exception):
    pass


class EmployeeVersionConflict(Exception):
    pass


class EmployeeNotProbation(Exception):
    pass


class EmployeeNotWorking(Exception):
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


class EmployeeTerminationDateBeforeHire(Exception):
    pass


class EmployeeTerminationDateInFuture(Exception):
    pass


class EmployeeRehireDateBeforeTermination(Exception):
    pass


class EmployeeNotTerminated(Exception):
    pass


class EmployeeConstraintConflict(Exception):
    pass


class EmployeeHandoverIncomplete(Exception):
    pass


class EmployeeTransferSameCompany(Exception):
    pass


class EmployeeDeleteProtected(Exception):
    pass


class EmployeeDeleteTerminated(Exception):
    pass


class EmployeeDateCorrectionInvalid(Exception):
    pass


class EmployeeSnapshotNotTerminated(Exception):
    pass


_CODE_CONSTRAINTS = {"employee_code_unique", "employee_code_reservation_pkey"}
_ADMINISTRATIVE_CONSTRAINTS = {
    "employee_department_company_fk",
    "employee_position_company_fk",
}
_HANDOVER_CONSTRAINTS = {
    "department_manager_company_fk",
    "cost_center_manager_company_fk",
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


def _get_employee_for_update(*, session: Session, employee_id: uuid.UUID) -> Employee:
    employee = session.exec(
        select(Employee)
        .where(Employee.id == employee_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()
    if employee is None:
        raise EmployeeNotFound
    return employee


def update_employee(
    *,
    session: Session,
    operator: User,
    employee_id: uuid.UUID,
    employee_in: EmployeeUpdate,
) -> EmployeePublic:
    preview = session.get(Employee, employee_id)
    if preview is None:
        raise EmployeeNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.EMPLOYEE,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=preview.company_id),
    )
    company_ids = {preview.company_id}
    if (
        "cost_center_id" in employee_in.model_fields_set
        and employee_in.cost_center_id is not None
    ):
        cost_center_preview = get_cost_center(
            session=session,
            operator=operator,
            cost_center_id=employee_in.cost_center_id,
        )
        company_ids.add(cost_center_preview.company_id)
    # The administrative company lock serializes its current reporting graph.
    # Include a submitted cost target's company and always use deterministic
    # company -> employee -> target lock order, including cross-company costs.
    for company_id in sorted(company_ids, key=lambda value: value.hex):
        lock_company_for_command(session=session, company_id=company_id)
    employee = _get_employee_for_update(session=session, employee_id=employee_id)
    if employee.version != employee_in.version:
        raise EmployeeVersionConflict

    department_changed = (
        employee_in.department_id is not None
        and employee_in.department_id != employee.department_id
    )
    position_changed = (
        employee_in.position_id is not None
        and employee_in.position_id != employee.position_id
    )
    supervisor_changed = (
        "supervisor_id" in employee_in.model_fields_set
        and employee_in.supervisor_id != employee.supervisor_id
    )
    cost_center_changed = (
        "cost_center_id" in employee_in.model_fields_set
        and employee_in.cost_center_id != employee.cost_center_id
    )
    if employee.status == EmployeeStatus.TERMINATED and (
        department_changed
        or position_changed
        or supervisor_changed
        or cost_center_changed
    ):
        raise EmployeeNotWorking
    if department_changed or position_changed:
        require_active_company_for_assignment(
            session=session, company_id=employee.company_id
        )
    if department_changed:
        assert employee_in.department_id is not None
        department = get_department_for_assignment(
            session=session, department_id=employee_in.department_id
        )
        if department.company_id != employee.company_id:
            raise EmployeeAdministrativeCompanyMismatch
        if not department.is_active:
            raise EmployeeDepartmentInactive
    if position_changed:
        assert employee_in.position_id is not None
        position = get_position_for_assignment(
            session=session, position_id=employee_in.position_id
        )
        if position.company_id != employee.company_id:
            raise EmployeeAdministrativeCompanyMismatch
        if not position.is_active:
            raise EmployeePositionInactive
    if cost_center_changed and employee_in.cost_center_id is not None:
        cost_center_preview = get_cost_center(
            session=session,
            operator=operator,
            cost_center_id=employee_in.cost_center_id,
        )
        require_active_company_for_assignment(
            session=session, company_id=cost_center_preview.company_id
        )
        cost_center = get_cost_center_for_assignment(
            session=session, cost_center_id=employee_in.cost_center_id
        )
        if not cost_center.is_active:
            raise EmployeeCostCenterInactive
    if supervisor_changed and employee_in.supervisor_id is not None:
        _validate_current_supervisor(
            session=session,
            supervisor_id=employee_in.supervisor_id,
            company_id=employee.company_id,
            employee_id=employee.id,
        )

    changes = employee_in.model_dump(exclude_unset=True)
    changes.pop("version")
    employee.sqlmodel_update(changes)
    employee.version += 1
    try:
        session.add(employee)
        session.commit()
    except IntegrityError as error:
        session.rollback()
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


def confirm_employee(
    *,
    session: Session,
    operator: User,
    employee_id: uuid.UUID,
    command_in: EmployeeCommand,
) -> EmployeePublic:
    employee = _get_employee_for_update(session=session, employee_id=employee_id)
    authorize(
        operator=operator,
        resource=AdministrativeResource.EMPLOYEE,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=employee.company_id),
    )
    if employee.version != command_in.version:
        raise EmployeeVersionConflict
    if employee.status != EmployeeStatus.PROBATION:
        raise EmployeeNotProbation

    employee.status = EmployeeStatus.ACTIVE
    employee.version += 1
    try:
        session.add(employee)
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(employee)
    return _employee_public(session=session, operator=operator, employee=employee)


def correct_employee_code(
    *,
    session: Session,
    operator: User,
    employee_id: uuid.UUID,
    correction_in: EmployeeCodeCorrection,
) -> EmployeePublic:
    """Fix a mistyped employee code for any lifecycle state.

    The employee keeps its internal identity, status, and every current
    assignment. The previous comparison key stays permanently reserved, and
    because matching only reads the current code key, the old code stops
    resolving to this employee.
    """
    employee = _get_employee_for_update(session=session, employee_id=employee_id)
    authorize(
        operator=operator,
        resource=AdministrativeResource.EMPLOYEE,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=employee.company_id),
    )
    if employee.version != correction_in.version:
        raise EmployeeVersionConflict

    code = normalize_code(correction_in.code)
    code_key = code_comparison_key(code)
    if code_key != employee.code_key:
        if session.get(EmployeeCodeReservation, code_key) is not None:
            raise EmployeeCodeConflict
        # Only a genuinely new comparison key allocates an occupation;
        # case-only or canonically equivalent changes reuse the current one.
        session.add(EmployeeCodeReservation(code_key=code_key))
    employee.code = code
    employee.code_key = code_key
    employee.version += 1
    try:
        session.add(employee)
        session.commit()
    except IntegrityError:
        session.rollback()
        raise EmployeeCodeConflict
    except Exception:
        session.rollback()
        raise
    session.refresh(employee)
    return _employee_public(session=session, operator=operator, employee=employee)


def correct_employee_dates(
    *,
    session: Session,
    operator: User,
    employee_id: uuid.UUID,
    correction_in: EmployeeDateCorrection,
) -> EmployeePublic:
    """Fix hire and termination dates without moving the lifecycle state.

    Omitted fields keep their current values. The status/date combination,
    this segment's ordering, and the actual processing date stay enforced, so
    a correction can never introduce or clear a termination date.
    """
    employee = _get_employee_for_update(session=session, employee_id=employee_id)
    authorize(
        operator=operator,
        resource=AdministrativeResource.EMPLOYEE,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=employee.company_id),
    )
    if employee.version != correction_in.version:
        raise EmployeeVersionConflict

    termination_submitted = "termination_date" in correction_in.model_fields_set
    # An explicit null hire date is rejected by the schema, so a None value
    # here always means "keep the current hire date".
    hire_date = (
        correction_in.hire_date
        if correction_in.hire_date is not None
        else employee.hire_date
    )
    termination_date = (
        correction_in.termination_date
        if termination_submitted
        else employee.termination_date
    )

    if employee.status == EmployeeStatus.TERMINATED:
        # A terminated employee always keeps a termination date within this
        # segment; clearing it would change the lifecycle state.
        if termination_date is None:
            raise EmployeeDateCorrectionInvalid
        if hire_date > _current_date():
            raise EmployeeHireDateInFuture
        if termination_date > _current_date():
            raise EmployeeTerminationDateInFuture
        if termination_date < hire_date:
            raise EmployeeTerminationDateBeforeHire
    else:
        # A working employee keeps an empty termination date; submitting one
        # is a lifecycle change that only the terminate command may perform.
        if termination_submitted:
            raise EmployeeDateCorrectionInvalid
        if hire_date > _current_date():
            raise EmployeeHireDateInFuture

    changes = correction_in.model_dump(exclude_unset=True)
    changes.pop("version")
    employee.sqlmodel_update(changes)
    employee.version += 1
    try:
        session.add(employee)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if any(has_sqlstate(error, sqlstate) for sqlstate in {"23503", "23514"}):
            raise EmployeeConstraintConflict
        raise
    except Exception:
        session.rollback()
        raise
    session.refresh(employee)
    return _employee_public(session=session, operator=operator, employee=employee)


def _validate_snapshot_supervisor(
    *, session: Session, supervisor_id: uuid.UUID, employee_id: uuid.UUID
) -> None:
    """Restore-fact validation for a frozen termination snapshot supervisor.

    Any still-existing employee other than the employee themself qualifies,
    regardless of company or working status. The snapshot never joins the
    current reporting graph, so no cycle or handover check applies.
    """
    supervisor = session.get(Employee, supervisor_id)
    if supervisor is None:
        raise EmployeeSupervisorNotFound
    if supervisor.id == employee_id:
        raise EmployeeSupervisorCycle


def correct_employee_snapshot(
    *,
    session: Session,
    operator: User,
    employee_id: uuid.UUID,
    correction_in: EmployeeSnapshotCorrection,
) -> EmployeePublic:
    """Correct the frozen administrative, cost, or supervisor snapshot.

    Only a terminated employee has a snapshot. Unchanged references keep
    deactivated targets, while every newly submitted target and its owning
    company must currently be available. Corrections never touch the
    employee status and never build employment history.
    """
    preview = session.get(Employee, employee_id)
    if preview is None:
        raise EmployeeNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.EMPLOYEE,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=preview.company_id),
    )
    company_changed = (
        "company_id" in correction_in.model_fields_set
        and correction_in.company_id != preview.company_id
    )
    if correction_in.company_id is not None and correction_in.company_id != (
        preview.company_id
    ):
        authorize(
            operator=operator,
            resource=AdministrativeResource.EMPLOYEE,
            action=AdministrativeAction.UPDATE,
            context=AdministrativeContext(company_id=correction_in.company_id),
        )

    company_ids = {preview.company_id}
    if correction_in.company_id is not None:
        company_ids.add(correction_in.company_id)
    cost_center_preview = None
    if (
        "cost_center_id" in correction_in.model_fields_set
        and correction_in.cost_center_id is not None
    ):
        cost_center_preview = get_cost_center(
            session=session,
            operator=operator,
            cost_center_id=correction_in.cost_center_id,
        )
        company_ids.add(cost_center_preview.company_id)
    # The administrative company lock serializes its snapshots; include a
    # submitted cost target's company and always use a deterministic
    # company -> employee lock order, including cross-company costs.
    for company_id in sorted(company_ids, key=lambda value: value.hex):
        lock_company_for_command(session=session, company_id=company_id)
    employee = _get_employee_for_update(session=session, employee_id=employee_id)
    if employee.version != correction_in.version:
        raise EmployeeVersionConflict
    if employee.status != EmployeeStatus.TERMINATED:
        raise EmployeeSnapshotNotTerminated

    department_changed = (
        "department_id" in correction_in.model_fields_set
        and correction_in.department_id != employee.department_id
    )
    position_changed = (
        "position_id" in correction_in.model_fields_set
        and correction_in.position_id != employee.position_id
    )
    effective_company_id = (
        correction_in.company_id
        if "company_id" in correction_in.model_fields_set
        else employee.company_id
    )
    if (department_changed or position_changed) and not company_changed:
        # A deactivated company cannot accept new administrative assignments,
        # exactly as in ordinary editing; kept references are unaffected.
        # The schema rejects an explicit null company, so the effective
        # company always exists.
        assert effective_company_id is not None
        require_active_company_for_assignment(
            session=session, company_id=effective_company_id
        )
    if company_changed:
        assert correction_in.company_id is not None
        require_active_company_for_assignment(
            session=session, company_id=correction_in.company_id
        )
        # Kept department and position references belong to the previous
        # company, so changing the company requires the full trio.
        if not department_changed or not position_changed:
            raise EmployeeAdministrativeCompanyMismatch
    if department_changed:
        assert correction_in.department_id is not None
        department = get_department_for_assignment(
            session=session, department_id=correction_in.department_id
        )
        if department.company_id != effective_company_id:
            raise EmployeeAdministrativeCompanyMismatch
        if not department.is_active:
            raise EmployeeDepartmentInactive
    if position_changed:
        assert correction_in.position_id is not None
        position = get_position_for_assignment(
            session=session, position_id=correction_in.position_id
        )
        if position.company_id != effective_company_id:
            raise EmployeeAdministrativeCompanyMismatch
        if not position.is_active:
            raise EmployeePositionInactive
    if (
        "cost_center_id" in correction_in.model_fields_set
        and correction_in.cost_center_id != employee.cost_center_id
        and correction_in.cost_center_id is not None
    ):
        assert cost_center_preview is not None
        require_active_company_for_assignment(
            session=session, company_id=cost_center_preview.company_id
        )
        cost_center = get_cost_center_for_assignment(
            session=session, cost_center_id=correction_in.cost_center_id
        )
        if not cost_center.is_active:
            raise EmployeeCostCenterInactive
    if (
        "supervisor_id" in correction_in.model_fields_set
        and correction_in.supervisor_id != employee.supervisor_id
        and correction_in.supervisor_id is not None
    ):
        _validate_snapshot_supervisor(
            session=session,
            supervisor_id=correction_in.supervisor_id,
            employee_id=employee.id,
        )

    changes = correction_in.model_dump(exclude_unset=True)
    changes.pop("version")
    employee.sqlmodel_update(changes)
    employee.version += 1
    try:
        session.add(employee)
        session.commit()
    except IntegrityError as error:
        session.rollback()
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


def _require_handover_complete(*, session: Session, employee_id: uuid.UUID) -> None:
    has_current_direct_reports = (
        session.exec(
            select(Employee.id).where(
                Employee.supervisor_id == employee_id,
                Employee.status != EmployeeStatus.TERMINATED,
            )
        ).first()
        is not None
    )
    has_department_responsibilities = (
        session.exec(
            select(Department.id).where(Department.manager_id == employee_id)
        ).first()
        is not None
    )
    has_cost_center_responsibilities = (
        session.exec(
            select(CostCenter.id).where(CostCenter.manager_id == employee_id)
        ).first()
        is not None
    )
    if (
        has_current_direct_reports
        or has_department_responsibilities
        or has_cost_center_responsibilities
    ):
        raise EmployeeHandoverIncomplete


def _run_employee_command_with_transient_retries[T](
    *, session: Session, operation: Callable[[], T]
) -> T:
    attempts = 0
    while True:
        try:
            return operation()
        except DBAPIError as error:
            session.rollback()
            attempts += 1
            transient = any(
                has_sqlstate(error, sqlstate) for sqlstate in {"40001", "40P01"}
            )
            if not transient or attempts == 3:
                raise


def _terminate_employee_once(
    *,
    session: Session,
    operator: User,
    employee_id: uuid.UUID,
    command_in: EmployeeTerminateCommand,
) -> Employee:
    preview = session.get(Employee, employee_id)
    if preview is None:
        raise EmployeeNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.EMPLOYEE,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=preview.company_id),
    )
    lock_company_for_command(session=session, company_id=preview.company_id)
    employee = _get_employee_for_update(session=session, employee_id=employee_id)
    if employee.version != command_in.version:
        raise EmployeeVersionConflict
    if employee.status not in {EmployeeStatus.PROBATION, EmployeeStatus.ACTIVE}:
        raise EmployeeNotWorking
    if command_in.termination_date < employee.hire_date:
        raise EmployeeTerminationDateBeforeHire
    if command_in.termination_date > _current_date():
        raise EmployeeTerminationDateInFuture
    _require_handover_complete(session=session, employee_id=employee.id)

    employee.status = EmployeeStatus.TERMINATED
    employee.termination_date = command_in.termination_date
    employee.version += 1
    try:
        session.add(employee)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if has_integrity_constraint(error, _HANDOVER_CONSTRAINTS):
            raise EmployeeHandoverIncomplete
        if any(
            has_sqlstate(error, sqlstate) for sqlstate in {"23503", "23514", "23001"}
        ):
            raise EmployeeConstraintConflict
        raise
    except Exception:
        session.rollback()
        raise
    return employee


def terminate_employee(
    *,
    session: Session,
    operator: User,
    employee_id: uuid.UUID,
    command_in: EmployeeTerminateCommand,
) -> EmployeePublic:
    employee = _run_employee_command_with_transient_retries(
        session=session,
        operation=lambda: _terminate_employee_once(
            session=session,
            operator=operator,
            employee_id=employee_id,
            command_in=command_in,
        ),
    )

    session.refresh(employee)
    return _employee_public(session=session, operator=operator, employee=employee)


def _transfer_employee_once(
    *,
    session: Session,
    operator: User,
    employee_id: uuid.UUID,
    command_in: EmployeeTransferCommand,
) -> Employee:
    preview = session.get(Employee, employee_id)
    if preview is None:
        raise EmployeeNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.EMPLOYEE,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=preview.company_id),
    )
    authorize(
        operator=operator,
        resource=AdministrativeResource.EMPLOYEE,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=command_in.company_id),
    )

    company_ids = {preview.company_id, command_in.company_id}
    for company_id in sorted(company_ids, key=lambda value: value.hex):
        if company_id == command_in.company_id:
            require_active_company_for_assignment(
                session=session, company_id=company_id
            )
        else:
            lock_company_for_command(session=session, company_id=company_id)

    employee = _get_employee_for_update(session=session, employee_id=employee_id)
    if employee.version != command_in.version:
        raise EmployeeVersionConflict
    if employee.status not in {EmployeeStatus.PROBATION, EmployeeStatus.ACTIVE}:
        raise EmployeeNotWorking
    if employee.company_id == command_in.company_id:
        raise EmployeeTransferSameCompany

    department = get_department_for_assignment(
        session=session, department_id=command_in.department_id
    )
    position = get_position_for_assignment(
        session=session, position_id=command_in.position_id
    )
    if (
        department.company_id != command_in.company_id
        or position.company_id != command_in.company_id
    ):
        raise EmployeeAdministrativeCompanyMismatch
    if not department.is_active:
        raise EmployeeDepartmentInactive
    if not position.is_active:
        raise EmployeePositionInactive
    if command_in.supervisor_id is not None:
        _validate_current_supervisor(
            session=session,
            supervisor_id=command_in.supervisor_id,
            company_id=command_in.company_id,
            employee_id=employee.id,
        )
    _require_handover_complete(session=session, employee_id=employee.id)

    employee.company_id = command_in.company_id
    employee.department_id = command_in.department_id
    employee.position_id = command_in.position_id
    employee.supervisor_id = command_in.supervisor_id
    employee.version += 1
    try:
        session.add(employee)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if has_integrity_constraint(error, _ADMINISTRATIVE_CONSTRAINTS):
            raise EmployeeAdministrativeCompanyMismatch
        if has_integrity_constraint(error, _HANDOVER_CONSTRAINTS):
            raise EmployeeHandoverIncomplete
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
    return employee


def transfer_employee(
    *,
    session: Session,
    operator: User,
    employee_id: uuid.UUID,
    command_in: EmployeeTransferCommand,
) -> EmployeePublic:
    employee = _run_employee_command_with_transient_retries(
        session=session,
        operation=lambda: _transfer_employee_once(
            session=session,
            operator=operator,
            employee_id=employee_id,
            command_in=command_in,
        ),
    )

    session.refresh(employee)
    return _employee_public(session=session, operator=operator, employee=employee)


def _migrate_employee_cost_assignments_once(
    *,
    session: Session,
    operator: User,
    command_in: EmployeeCostMigrationCommand,
) -> list[Employee]:
    preview_ids = [item.employee_id for item in command_in.employees]
    previews: dict[uuid.UUID, Employee] = {}
    for employee_id in preview_ids:
        preview = session.get(Employee, employee_id)
        if preview is None:
            raise EmployeeNotFound
        authorize(
            operator=operator,
            resource=AdministrativeResource.EMPLOYEE,
            action=AdministrativeAction.UPDATE,
            context=AdministrativeContext(company_id=preview.company_id),
        )
        previews[preview.id] = preview

    cost_center_preview = None
    if command_in.cost_center_id is not None:
        cost_center_preview = get_cost_center(
            session=session,
            operator=operator,
            cost_center_id=command_in.cost_center_id,
        )

    company_ids = {employee.company_id for employee in previews.values()}
    if cost_center_preview is not None:
        company_ids.add(cost_center_preview.company_id)
    # The administrative company lock serializes each selected employee's
    # current relationships. Include the cost target's company and always use
    # the deterministic company -> employee -> target lock order, including
    # cross-company cost targets.
    for company_id in sorted(company_ids, key=lambda value: value.hex):
        lock_company_for_command(session=session, company_id=company_id)
    if cost_center_preview is not None:
        require_active_company_for_assignment(
            session=session, company_id=cost_center_preview.company_id
        )

    ordered_items = sorted(command_in.employees, key=lambda item: item.employee_id.hex)
    employees = [
        _get_employee_for_update(session=session, employee_id=item.employee_id)
        for item in ordered_items
    ]
    for employee, item in zip(employees, ordered_items, strict=True):
        if employee.version != item.version:
            raise EmployeeVersionConflict
        if employee.status not in {EmployeeStatus.PROBATION, EmployeeStatus.ACTIVE}:
            raise EmployeeNotWorking
    if command_in.cost_center_id is not None:
        cost_center = get_cost_center_for_assignment(
            session=session, cost_center_id=command_in.cost_center_id
        )
        if not cost_center.is_active:
            raise EmployeeCostCenterInactive

    for employee in employees:
        employee.cost_center_id = command_in.cost_center_id
        employee.version += 1
        session.add(employee)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if any(
            has_sqlstate(error, sqlstate) for sqlstate in {"23503", "23514", "23001"}
        ):
            raise EmployeeConstraintConflict
        raise
    except Exception:
        session.rollback()
        raise
    return employees


def migrate_employee_cost_assignments(
    *,
    session: Session,
    operator: User,
    command_in: EmployeeCostMigrationCommand,
) -> EmployeesPublic:
    """Move a selected batch of working employees to one cost assignment.

    Only the explicitly selected working employees change, and only their
    current cost attribution and version: administrative assignments, employee
    status, supervisor and manager relationships, and termination snapshots
    stay untouched, and no attribution history is built. The whole batch is
    all-or-nothing: any selected employee no longer working, version stale, or
    an unavailable target keeps every original value and returns a stable
    conflict.
    """
    employees = _run_employee_command_with_transient_retries(
        session=session,
        operation=lambda: _migrate_employee_cost_assignments_once(
            session=session, operator=operator, command_in=command_in
        ),
    )
    data = [
        _employee_public(session=session, operator=operator, employee=employee)
        for employee in employees
    ]
    return EmployeesPublic(data=data, count=len(data))


def _rehire_employee_once(
    *,
    session: Session,
    operator: User,
    employee_id: uuid.UUID,
    command_in: EmployeeRehireCommand,
) -> Employee:
    preview = session.get(Employee, employee_id)
    if preview is None:
        raise EmployeeNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.EMPLOYEE,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=preview.company_id),
    )
    if command_in.company_id != preview.company_id:
        authorize(
            operator=operator,
            resource=AdministrativeResource.EMPLOYEE,
            action=AdministrativeAction.UPDATE,
            context=AdministrativeContext(company_id=command_in.company_id),
        )

    cost_company_id: uuid.UUID | None = None
    if command_in.cost_assignment == "keep":
        if preview.cost_center_id is not None:
            kept_cost_center_preview = get_cost_center(
                session=session,
                operator=operator,
                cost_center_id=preview.cost_center_id,
            )
            cost_company_id = kept_cost_center_preview.company_id
    elif command_in.cost_assignment == "change":
        assert command_in.cost_center_id is not None
        new_cost_center = get_cost_center(
            session=session,
            operator=operator,
            cost_center_id=command_in.cost_center_id,
        )
        cost_company_id = new_cost_center.company_id

    company_ids = {preview.company_id, command_in.company_id}
    if cost_company_id is not None:
        company_ids.add(cost_company_id)
    # The administrative company lock serializes its current reporting graph
    # and its kept or new cost target. Always use the deterministic
    # company -> employee -> target lock order, including cross-company costs.
    for company_id in sorted(company_ids, key=lambda value: value.hex):
        lock_company_for_command(session=session, company_id=company_id)
    require_active_company_for_assignment(
        session=session, company_id=command_in.company_id
    )

    employee = _get_employee_for_update(session=session, employee_id=employee_id)
    if employee.version != command_in.version:
        raise EmployeeVersionConflict
    if employee.status != EmployeeStatus.TERMINATED:
        raise EmployeeNotTerminated
    assert employee.termination_date is not None
    if command_in.hire_date < employee.termination_date:
        raise EmployeeRehireDateBeforeTermination
    if command_in.hire_date > _current_date():
        raise EmployeeHireDateInFuture

    department = get_department_for_assignment(
        session=session, department_id=command_in.department_id
    )
    position = get_position_for_assignment(
        session=session, position_id=command_in.position_id
    )
    if (
        department.company_id != command_in.company_id
        or position.company_id != command_in.company_id
    ):
        raise EmployeeAdministrativeCompanyMismatch
    if not department.is_active:
        raise EmployeeDepartmentInactive
    if not position.is_active:
        raise EmployeePositionInactive

    # Keeping the previous cost assignment also establishes a new current
    # value, so a deactivated center or its deactivated company forces an
    # explicit change or unassignment instead of a silent carry-over.
    if command_in.cost_assignment == "keep":
        cost_center_id = employee.cost_center_id
        if cost_center_id is not None:
            assert cost_company_id is not None
            require_active_company_for_assignment(
                session=session, company_id=cost_company_id
            )
            kept_cost_center = get_cost_center_for_assignment(
                session=session, cost_center_id=cost_center_id
            )
            if not kept_cost_center.is_active:
                raise EmployeeCostCenterInactive
    elif command_in.cost_assignment == "unassigned":
        cost_center_id = None
    else:
        assert command_in.cost_center_id is not None
        assert cost_company_id is not None
        require_active_company_for_assignment(
            session=session, company_id=cost_company_id
        )
        new_cost_center = get_cost_center_for_assignment(
            session=session, cost_center_id=command_in.cost_center_id
        )
        if not new_cost_center.is_active:
            raise EmployeeCostCenterInactive
        cost_center_id = new_cost_center.id

    if command_in.supervisor_id is not None:
        _validate_current_supervisor(
            session=session,
            supervisor_id=command_in.supervisor_id,
            company_id=command_in.company_id,
            employee_id=employee.id,
        )

    employee.status = EmployeeStatus(command_in.status)
    employee.hire_date = command_in.hire_date
    employee.termination_date = None
    employee.company_id = command_in.company_id
    employee.department_id = department.id
    employee.position_id = position.id
    employee.supervisor_id = command_in.supervisor_id
    employee.cost_center_id = cost_center_id
    employee.version += 1
    try:
        session.add(employee)
        session.commit()
    except IntegrityError as error:
        session.rollback()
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
    return employee


def rehire_employee(
    *,
    session: Session,
    operator: User,
    employee_id: uuid.UUID,
    command_in: EmployeeRehireCommand,
) -> EmployeePublic:
    """Re-onboard a terminated employee with explicitly confirmed values.

    The internal identity and the employee code survive; the new status may
    only be probation or active. The new hire date must not precede the
    previous termination date and may not be later than the actual
    processing date. Success overwrites the previous administrative
    assignment, supervisor, cost assignment, and dates with the confirmed
    current values and clears the termination date, so no employment
    history is built.
    """
    employee = _run_employee_command_with_transient_retries(
        session=session,
        operation=lambda: _rehire_employee_once(
            session=session,
            operator=operator,
            employee_id=employee_id,
            command_in=command_in,
        ),
    )

    session.refresh(employee)
    return _employee_public(session=session, operator=operator, employee=employee)


def _compare_employees(left: Employee, right: Employee) -> int:
    comparison = compare_natural_codes(left.code_key, right.code_key)
    if comparison != 0:
        return comparison
    return (left.id.hex > right.id.hex) - (left.id.hex < right.id.hex)


def list_employees(
    *, session: Session, operator: User, query: EmployeeQuery
) -> EmployeesPublic:
    authorize(
        operator=operator,
        resource=AdministrativeResource.EMPLOYEE,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(),
    )
    statement = select(Employee)
    if query.company_id is not None:
        get_company(session=session, operator=operator, company_id=query.company_id)
        statement = statement.where(Employee.company_id == query.company_id)
    if query.cost_company_id is not None:
        cost_center_ids = list_company_cost_center_ids(
            session=session, operator=operator, company_id=query.cost_company_id
        )
        statement = statement.where(col(Employee.cost_center_id).in_(cost_center_ids))
    if query.department_id is not None:
        if query.department_scope == "subtree":
            department_ids = get_department_subtree_ids(
                session=session, operator=operator, department_id=query.department_id
            )
        else:
            get_department(
                session=session, operator=operator, department_id=query.department_id
            )
            department_ids = {query.department_id}
        statement = statement.where(col(Employee.department_id).in_(department_ids))
    if query.cost_center_id is not None:
        if query.cost_center_scope == "subtree":
            cost_center_ids = get_cost_center_subtree_ids(
                session=session, operator=operator, cost_center_id=query.cost_center_id
            )
        else:
            get_cost_center(
                session=session, operator=operator, cost_center_id=query.cost_center_id
            )
            cost_center_ids = {query.cost_center_id}
        statement = statement.where(col(Employee.cost_center_id).in_(cost_center_ids))

    employees = session.exec(statement).all()
    employees = sorted(employees, key=cmp_to_key(_compare_employees))
    if query.sort_order == "desc":
        employees.reverse()
    count = len(employees)
    employees = employees[query.skip : query.skip + query.limit]
    data = [
        _employee_public(session=session, operator=operator, employee=employee)
        for employee in employees
    ]
    return EmployeesPublic(data=data, count=count)


def _validate_current_supervisor(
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
        _validate_current_supervisor(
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


def delete_employee(
    *,
    session: Session,
    operator: User,
    employee_id: uuid.UUID,
    command_in: EmployeeCommand,
) -> None:
    """Physically delete an explicitly confirmed miscreated working employee.

    Terminated employees are never deletable, and any surviving inbound
    reference (current direct report, frozen termination snapshot supervisor,
    department manager, or cost center manager) blocks deletion. Restrict
    foreign keys remain the concurrency backstop against parallel
    assignments.
    """
    preview = session.get(Employee, employee_id)
    if preview is None:
        raise EmployeeNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.EMPLOYEE,
        action=AdministrativeAction.DELETE,
        context=AdministrativeContext(company_id=preview.company_id),
    )
    # Company -> employee matches the established employee command lock order.
    lock_company_for_command(session=session, company_id=preview.company_id)
    employee = _get_employee_for_update(session=session, employee_id=employee_id)
    if employee.version != command_in.version:
        raise EmployeeVersionConflict
    if employee.status == EmployeeStatus.TERMINATED:
        raise EmployeeDeleteTerminated
    direct_report = session.exec(
        select(Employee.id).where(Employee.supervisor_id == employee.id).limit(1)
    ).first()
    if direct_report is not None:
        raise EmployeeDeleteProtected
    department_manager = session.exec(
        select(Department.id).where(Department.manager_id == employee.id).limit(1)
    ).first()
    if department_manager is not None:
        raise EmployeeDeleteProtected
    cost_center_manager = session.exec(
        select(CostCenter.id).where(CostCenter.manager_id == employee.id).limit(1)
    ).first()
    if cost_center_manager is not None:
        raise EmployeeDeleteProtected
    try:
        session.delete(employee)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        # In a delete transaction every FK rejection represents an inbound
        # protected reference committed in parallel. Other integrity failures
        # remain unexpected.
        if has_sqlstate(error, "23503") or has_sqlstate(error, "23001"):
            raise EmployeeDeleteProtected
        raise
    except Exception:
        session.rollback()
        raise
