import uuid
from collections.abc import Callable
from functools import cmp_to_key

from sqlalchemy.exc import DBAPIError, IntegrityError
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
from app.administrative.models import Company
from app.administrative.service import (
    CompanyNotFound,
    lock_company_for_command,
    require_active_company_for_assignment,
)
from app.core.db import has_integrity_constraint, has_sqlstate
from app.cost_centers.models import CostCenter, CostCenterCodeReservation
from app.cost_centers.schemas import (
    CostCenterCodeCorrection,
    CostCenterCommand,
    CostCenterCreate,
    CostCenterManagerUpdate,
    CostCenterMigrateDeleteCommand,
    CostCenterParentUpdate,
    CostCenterPublic,
    CostCentersPublic,
    CostCenterUpdate,
)
from app.employees.assignments import (
    has_termination_snapshot_reference,
    migrate_working_cost_references,
)
from app.employees.responsibilities import (
    EmployeeResponsibilityConflict,
    get_employee_responsibility,
    lock_employee_responsibility,
    validate_employee_responsibility_company,
)
from app.models import User


class CostCenterCodeConflict(Exception):
    pass


class CostCenterNotFound(Exception):
    pass


class CostCenterVersionConflict(Exception):
    pass


class CostCenterDeleteProtected(Exception):
    pass


class CostCenterMigrationTargetInvalid(Exception):
    pass


class CostCenterMigrationTargetInactive(Exception):
    pass


class CostCenterParentNotFound(Exception):
    pass


class CostCenterParentInactive(Exception):
    pass


class CostCenterCompanyMismatch(Exception):
    pass


class CostCenterCycle(Exception):
    pass


_CODE_CONSTRAINTS = {
    "cost_center_company_code_unique",
    "cost_center_code_reservation_pkey",
}


def _cost_center_public(
    *, session: Session, cost_center: CostCenter
) -> CostCenterPublic:
    manager = None
    if cost_center.manager_id is not None:
        manager = get_employee_responsibility(
            session=session, employee_id=cost_center.manager_id
        )
    return CostCenterPublic(
        id=cost_center.id,
        company_id=cost_center.company_id,
        code=cost_center.code,
        name=cost_center.name,
        parent_id=cost_center.parent_id,
        manager_id=cost_center.manager_id,
        manager=manager,
        sort_order=cost_center.sort_order,
        note=cost_center.note,
        is_active=cost_center.is_active,
        version=cost_center.version,
    )


def _lock_company(*, session: Session, company_id: uuid.UUID) -> Company:
    company = session.exec(
        select(Company).where(Company.id == company_id).with_for_update()
    ).one_or_none()
    if company is None:
        raise CompanyNotFound
    return company


def _get_cost_center_for_update(
    *, session: Session, cost_center_id: uuid.UUID
) -> CostCenter:
    cost_center = session.exec(
        select(CostCenter)
        .where(CostCenter.id == cost_center_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()
    if cost_center is None:
        raise CostCenterNotFound
    return cost_center


def get_cost_center_for_assignment(
    *, session: Session, cost_center_id: uuid.UUID
) -> CostCenterPublic:
    """Lock and return a cost center in the caller's assignment transaction."""
    cost_center = _get_cost_center_for_update(
        session=session, cost_center_id=cost_center_id
    )
    return _cost_center_public(session=session, cost_center=cost_center)


def _lock_cost_center_for_command(
    *,
    session: Session,
    operator: User,
    cost_center_id: uuid.UUID,
    action: AdministrativeAction,
) -> CostCenter:
    # Discover the graph first, then enforce the global company -> cost_center
    # lock order. The locked read below rechecks identity and current version.
    current = session.get(CostCenter, cost_center_id)
    if current is None:
        raise CostCenterNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.COST_CENTER,
        action=action,
        context=AdministrativeContext(company_id=current.company_id),
    )
    _lock_company(session=session, company_id=current.company_id)
    return _get_cost_center_for_update(session=session, cost_center_id=cost_center_id)


def _get_parent_for_update(
    *,
    session: Session,
    company_id: uuid.UUID,
    parent_id: uuid.UUID,
    require_active: bool = True,
) -> CostCenter:
    # A foreign parent must be rejected before taking its row lock. Otherwise
    # opposite cross-company moves can each hold their own node and deadlock
    # waiting for the other node. Same-company graph changes already hold the
    # company lock, so the locked read below rechecks current state safely.
    parent = session.get(CostCenter, parent_id)
    if parent is None:
        raise CostCenterParentNotFound
    if parent.company_id != company_id:
        raise CostCenterCompanyMismatch
    parent = session.exec(
        select(CostCenter)
        .where(CostCenter.id == parent_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()
    if parent is None:
        raise CostCenterParentNotFound
    if parent.company_id != company_id:
        raise CostCenterCompanyMismatch
    if require_active and not parent.is_active:
        raise CostCenterParentInactive
    return parent


def _assert_not_cost_center_cycle(
    *, session: Session, cost_center: CostCenter, proposed_parent: CostCenter
) -> None:
    current: CostCenter | None = proposed_parent
    visited: set[uuid.UUID] = set()
    while current is not None:
        if current.id == cost_center.id or current.id in visited:
            raise CostCenterCycle
        visited.add(current.id)
        if current.parent_id is None:
            return
        # The company graph lock keeps this ancestor chain stable. No recursive
        # query or Python recursion is needed for arbitrarily deep valid trees.
        current = session.get(CostCenter, current.parent_id)
        if current is not None and current.company_id != cost_center.company_id:
            raise CostCenterCompanyMismatch


def create_cost_center(
    *, session: Session, operator: User, cost_center_in: CostCenterCreate
) -> CostCenterPublic:
    authorize(
        operator=operator,
        resource=AdministrativeResource.COST_CENTER,
        action=AdministrativeAction.CREATE,
        context=AdministrativeContext(company_id=cost_center_in.company_id),
    )
    # The company row is the transaction-scoped lock for this company's whole
    # cost_center graph. Always acquire it before any cost_center row lock.
    require_active_company_for_assignment(
        session=session, company_id=cost_center_in.company_id
    )
    if cost_center_in.parent_id is not None:
        _get_parent_for_update(
            session=session,
            company_id=cost_center_in.company_id,
            parent_id=cost_center_in.parent_id,
        )

    code = normalize_code(cost_center_in.code)
    code_key = code_comparison_key(code)
    reservation_key = (cost_center_in.company_id, code_key)
    if session.get(CostCenterCodeReservation, reservation_key) is not None:
        raise CostCenterCodeConflict

    cost_center = CostCenter(
        company_id=cost_center_in.company_id,
        code=code,
        code_key=code_key,
        name=cost_center_in.name,
        parent_id=cost_center_in.parent_id,
        sort_order=cost_center_in.sort_order,
        note=cost_center_in.note,
    )
    try:
        session.add(
            CostCenterCodeReservation(
                company_id=cost_center_in.company_id, code_key=code_key
            )
        )
        session.add(cost_center)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if has_integrity_constraint(error, _CODE_CONSTRAINTS):
            raise CostCenterCodeConflict
        raise
    except Exception:
        session.rollback()
        raise
    session.refresh(cost_center)
    return _cost_center_public(session=session, cost_center=cost_center)


def get_cost_center(
    *, session: Session, operator: User, cost_center_id: uuid.UUID
) -> CostCenterPublic:
    cost_center = session.get(CostCenter, cost_center_id)
    if cost_center is None:
        raise CostCenterNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.COST_CENTER,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(company_id=cost_center.company_id),
    )
    return _cost_center_public(session=session, cost_center=cost_center)


def get_cost_center_by_code(
    *, session: Session, operator: User, company_id: uuid.UUID, code: str
) -> CostCenterPublic:
    authorize(
        operator=operator,
        resource=AdministrativeResource.COST_CENTER,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(company_id=company_id),
    )
    cost_center = session.exec(
        select(CostCenter).where(
            CostCenter.company_id == company_id,
            CostCenter.code_key == code_comparison_key(code),
        )
    ).one_or_none()
    if cost_center is None:
        raise CostCenterNotFound
    return _cost_center_public(session=session, cost_center=cost_center)


def update_cost_center(
    *,
    session: Session,
    operator: User,
    cost_center_id: uuid.UUID,
    cost_center_in: CostCenterUpdate,
) -> CostCenterPublic:
    cost_center = _lock_cost_center_for_command(
        session=session,
        operator=operator,
        cost_center_id=cost_center_id,
        action=AdministrativeAction.UPDATE,
    )
    if cost_center.version != cost_center_in.version:
        raise CostCenterVersionConflict
    cost_center.name = cost_center_in.name
    cost_center.sort_order = cost_center_in.sort_order
    cost_center.note = cost_center_in.note
    cost_center.version += 1
    try:
        session.add(cost_center)
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(cost_center)
    return _cost_center_public(session=session, cost_center=cost_center)


def correct_cost_center_code(
    *,
    session: Session,
    operator: User,
    cost_center_id: uuid.UUID,
    correction_in: CostCenterCodeCorrection,
) -> CostCenterPublic:
    cost_center = _lock_cost_center_for_command(
        session=session,
        operator=operator,
        cost_center_id=cost_center_id,
        action=AdministrativeAction.UPDATE,
    )
    if cost_center.version != correction_in.version:
        raise CostCenterVersionConflict

    code = normalize_code(correction_in.code)
    code_key = code_comparison_key(code)
    if code_key != cost_center.code_key:
        reservation_key = (cost_center.company_id, code_key)
        if session.get(CostCenterCodeReservation, reservation_key) is not None:
            raise CostCenterCodeConflict
        session.add(
            CostCenterCodeReservation(
                company_id=cost_center.company_id, code_key=code_key
            )
        )
    cost_center.code = code
    cost_center.code_key = code_key
    cost_center.version += 1
    try:
        session.add(cost_center)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if has_integrity_constraint(error, _CODE_CONSTRAINTS):
            raise CostCenterCodeConflict
        raise
    except Exception:
        session.rollback()
        raise
    session.refresh(cost_center)
    return _cost_center_public(session=session, cost_center=cost_center)


def move_cost_center(
    *,
    session: Session,
    operator: User,
    cost_center_id: uuid.UUID,
    parent_in: CostCenterParentUpdate,
) -> CostCenterPublic:
    cost_center = _lock_cost_center_for_command(
        session=session,
        operator=operator,
        cost_center_id=cost_center_id,
        action=AdministrativeAction.UPDATE,
    )
    if cost_center.version != parent_in.version:
        raise CostCenterVersionConflict

    if parent_in.parent_id != cost_center.parent_id:
        proposed_parent: CostCenter | None = None
        if parent_in.parent_id is not None:
            if parent_in.parent_id == cost_center.id:
                raise CostCenterCycle
            proposed_parent = _get_parent_for_update(
                session=session,
                company_id=cost_center.company_id,
                parent_id=parent_in.parent_id,
                require_active=False,
            )
            _assert_not_cost_center_cycle(
                session=session,
                cost_center=cost_center,
                proposed_parent=proposed_parent,
            )
        # This is a new graph reference. The company row is already held by the
        # command lock, so this guard rechecks state without reversing lock order.
        require_active_company_for_assignment(
            session=session, company_id=cost_center.company_id
        )
        if proposed_parent is not None and not proposed_parent.is_active:
            raise CostCenterParentInactive

    cost_center.parent_id = parent_in.parent_id
    cost_center.version += 1
    try:
        session.add(cost_center)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if has_integrity_constraint(error, {"cost_center_parent_not_self_check"}):
            raise CostCenterCycle
        raise
    except Exception:
        session.rollback()
        raise
    session.refresh(cost_center)
    return _cost_center_public(session=session, cost_center=cost_center)


def set_cost_center_active(
    *,
    session: Session,
    operator: User,
    cost_center_id: uuid.UUID,
    command_in: CostCenterCommand,
    is_active: bool,
) -> CostCenterPublic:
    cost_center = _lock_cost_center_for_command(
        session=session,
        operator=operator,
        cost_center_id=cost_center_id,
        action=AdministrativeAction.UPDATE,
    )
    if cost_center.version != command_in.version:
        raise CostCenterVersionConflict
    cost_center.is_active = is_active
    cost_center.version += 1
    try:
        session.add(cost_center)
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(cost_center)
    return _cost_center_public(session=session, cost_center=cost_center)


def set_cost_center_manager(
    *,
    session: Session,
    operator: User,
    cost_center_id: uuid.UUID,
    manager_in: CostCenterManagerUpdate,
) -> CostCenterPublic:
    current = session.get(CostCenter, cost_center_id)
    if current is None:
        raise CostCenterNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.COST_CENTER,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=current.company_id),
    )
    if manager_in.manager_id is not None:
        validate_employee_responsibility_company(
            session=session,
            employee_id=manager_in.manager_id,
            company_id=current.company_id,
        )
    cost_center = _lock_cost_center_for_command(
        session=session,
        operator=operator,
        cost_center_id=cost_center_id,
        action=AdministrativeAction.UPDATE,
    )
    if cost_center.version != manager_in.version:
        raise CostCenterVersionConflict
    if manager_in.manager_id is not None:
        lock_employee_responsibility(
            session=session,
            employee_id=manager_in.manager_id,
            company_id=cost_center.company_id,
        )
    cost_center.manager_id = manager_in.manager_id
    cost_center.version += 1
    try:
        session.add(cost_center)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if has_integrity_constraint(error, {"cost_center_manager_company_fk"}) or any(
            has_sqlstate(error, state) for state in {"23503", "23001"}
        ):
            raise EmployeeResponsibilityConflict
        raise
    except Exception:
        session.rollback()
        raise
    session.refresh(cost_center)
    return _cost_center_public(session=session, cost_center=cost_center)


def delete_cost_center(
    *,
    session: Session,
    operator: User,
    cost_center_id: uuid.UUID,
    command_in: CostCenterCommand,
) -> None:
    cost_center = _lock_cost_center_for_command(
        session=session,
        operator=operator,
        cost_center_id=cost_center_id,
        action=AdministrativeAction.DELETE,
    )
    if cost_center.version != command_in.version:
        raise CostCenterVersionConflict
    direct_child = session.exec(
        select(CostCenter.id).where(CostCenter.parent_id == cost_center.id)
    ).first()
    if direct_child is not None:
        raise CostCenterDeleteProtected
    try:
        session.delete(cost_center)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        # In a delete transaction every FK rejection represents an inbound
        # protected reference. Other integrity failures remain unexpected.
        if has_sqlstate(error, "23503") or has_sqlstate(error, "23001"):
            raise CostCenterDeleteProtected
        raise
    except Exception:
        session.rollback()
        raise


def _run_cost_center_command_with_transient_retries[T](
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


def _migrate_and_delete_cost_center_once(
    *,
    session: Session,
    operator: User,
    cost_center_id: uuid.UUID,
    command_in: CostCenterMigrateDeleteCommand,
) -> None:
    source_preview = session.get(CostCenter, cost_center_id)
    if source_preview is None:
        raise CostCenterNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.COST_CENTER,
        action=AdministrativeAction.DELETE,
        context=AdministrativeContext(company_id=source_preview.company_id),
    )
    target_preview = None
    if command_in.target_cost_center_id is not None:
        if command_in.target_cost_center_id == cost_center_id:
            raise CostCenterMigrationTargetInvalid
        target_preview = get_cost_center(
            session=session,
            operator=operator,
            cost_center_id=command_in.target_cost_center_id,
        )

    company_ids = {source_preview.company_id}
    if target_preview is not None:
        company_ids.add(target_preview.company_id)
    # The source company row serializes every command that could assign one of
    # its centers, so the contract's discovery below is complete once these
    # locks are held. Always use the deterministic company -> employee ->
    # target lock order, including cross-company targets.
    for company_id in sorted(company_ids, key=lambda value: value.hex):
        lock_company_for_command(session=session, company_id=company_id)
    if target_preview is not None:
        require_active_company_for_assignment(
            session=session, company_id=target_preview.company_id
        )

    # Employee public contract: lock and move every working current reference
    # inside the caller's transaction, without an inner commit.
    migrate_working_cost_references(
        session=session,
        source_cost_center_id=source_preview.id,
        target_cost_center_id=command_in.target_cost_center_id,
    )

    source = _get_cost_center_for_update(session=session, cost_center_id=cost_center_id)
    if source.version != command_in.version:
        raise CostCenterVersionConflict
    direct_child = session.exec(
        select(CostCenter.id).where(CostCenter.parent_id == source.id)
    ).first()
    if direct_child is not None:
        raise CostCenterDeleteProtected
    if has_termination_snapshot_reference(session=session, cost_center_id=source.id):
        raise CostCenterDeleteProtected
    if target_preview is not None:
        assert command_in.target_cost_center_id is not None
        target = get_cost_center_for_assignment(
            session=session, cost_center_id=command_in.target_cost_center_id
        )
        if not target.is_active:
            raise CostCenterMigrationTargetInactive
    try:
        session.delete(source)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        # In a delete transaction every FK rejection represents an inbound
        # protected reference committed in parallel. Other integrity failures
        # remain unexpected.
        if has_sqlstate(error, "23503") or has_sqlstate(error, "23001"):
            raise CostCenterDeleteProtected
        raise
    except Exception:
        session.rollback()
        raise


def migrate_and_delete_cost_center(
    *,
    session: Session,
    operator: User,
    cost_center_id: uuid.UUID,
    command_in: CostCenterMigrateDeleteCommand,
) -> None:
    """Migrate all working current cost references, then delete the source.

    The cost-center application service orchestrates one transaction: recheck
    direct children and any termination snapshot reference, migrate every
    working current reference through the employee public contract, then
    delete the source center. Direct children, cross-company references that
    are not working current assignments, intermediate nodes, and any snapshot
    reference still block the deletion. Explicit business failures never retry;
    only transient database faults retry the whole transaction with a bound.
    """
    _run_cost_center_command_with_transient_retries(
        session=session,
        operation=lambda: _migrate_and_delete_cost_center_once(
            session=session,
            operator=operator,
            cost_center_id=cost_center_id,
            command_in=command_in,
        ),
    )


def _compare_cost_centers(left: CostCenter, right: CostCenter) -> int:
    if left.sort_order != right.sort_order:
        return -1 if left.sort_order < right.sort_order else 1
    comparison = compare_natural_codes(left.code_key, right.code_key)
    if comparison != 0:
        return comparison
    return (left.id.hex > right.id.hex) - (left.id.hex < right.id.hex)


def list_company_cost_center_ids(
    *, session: Session, operator: User, company_id: uuid.UUID
) -> set[uuid.UUID]:
    authorize(
        operator=operator,
        resource=AdministrativeResource.COST_CENTER,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(company_id=company_id),
    )
    if session.get(Company, company_id) is None:
        raise CompanyNotFound
    return set(
        session.exec(
            select(CostCenter.id).where(CostCenter.company_id == company_id)
        ).all()
    )


def get_cost_center_subtree_ids(
    *, session: Session, operator: User, cost_center_id: uuid.UUID
) -> set[uuid.UUID]:
    cost_center = get_cost_center(
        session=session, operator=operator, cost_center_id=cost_center_id
    )
    cost_centers = session.exec(
        select(CostCenter.id, CostCenter.parent_id).where(
            CostCenter.company_id == cost_center.company_id
        )
    ).all()
    children: dict[uuid.UUID | None, list[uuid.UUID]] = {}
    for candidate_id, parent_id in cost_centers:
        children.setdefault(parent_id, []).append(candidate_id)

    subtree_ids: set[uuid.UUID] = set()
    pending = [cost_center.id]
    while pending:
        current_id = pending.pop()
        if current_id in subtree_ids:
            continue
        subtree_ids.add(current_id)
        pending.extend(children.get(current_id, []))
    return subtree_ids


def list_cost_centers(
    *, session: Session, operator: User, company_id: uuid.UUID
) -> CostCentersPublic:
    authorize(
        operator=operator,
        resource=AdministrativeResource.COST_CENTER,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(company_id=company_id),
    )
    if session.get(Company, company_id) is None:
        raise CompanyNotFound
    cost_centers = session.exec(
        select(CostCenter).where(CostCenter.company_id == company_id)
    ).all()
    children: dict[uuid.UUID | None, list[CostCenter]] = {}
    for cost_center in cost_centers:
        children.setdefault(cost_center.parent_id, []).append(cost_center)
    for siblings in children.values():
        siblings.sort(key=cmp_to_key(_compare_cost_centers))

    ordered: list[CostCenter] = []
    pending = list(reversed(children.get(None, [])))
    while pending:
        cost_center = pending.pop()
        ordered.append(cost_center)
        pending.extend(reversed(children.get(cost_center.id, [])))
    data = [
        _cost_center_public(session=session, cost_center=cost_center)
        for cost_center in ordered
    ]
    return CostCentersPublic(data=data, count=len(data))
