"""Employee public contract for cross-module cost-reference maintenance.

The cost-center module reaches current employee cost references only through
this module: stable internal identities, locked rechecks, and its own stable
conflicts. It never touches another module's ORM entities directly and never
commits, so a caller such as the cost-center application service keeps owning
one transaction for the whole orchestration.
"""

import uuid

from sqlmodel import Session, select

from app.employees.models import Employee, EmployeeStatus


class EmployeeCostReferenceNotWorking(Exception):
    """A locked assignee is no longer probationary or active."""


class EmployeeCostReferenceChanged(Exception):
    """A locked assignee no longer references the expected cost center."""


def list_working_cost_reference_employee_ids(
    *, session: Session, cost_center_id: uuid.UUID
) -> list[uuid.UUID]:
    """Discover working employees currently assigned to the cost center."""
    return list(
        session.exec(
            select(Employee.id).where(
                Employee.cost_center_id == cost_center_id,
                Employee.status != EmployeeStatus.TERMINATED,
            )
        ).all()
    )


def has_termination_snapshot_reference(
    *, session: Session, cost_center_id: uuid.UUID
) -> bool:
    """Report whether a frozen termination snapshot still references the center."""
    return (
        session.exec(
            select(Employee.id).where(
                Employee.cost_center_id == cost_center_id,
                Employee.status == EmployeeStatus.TERMINATED,
            )
        ).first()
        is not None
    )


def migrate_working_cost_references(
    *,
    session: Session,
    source_cost_center_id: uuid.UUID,
    target_cost_center_id: uuid.UUID | None,
) -> list[Employee]:
    """Move every working current cost reference off the source center.

    The caller's transaction must already hold the source company row, which
    serializes every command that could add an assignment to one of its
    centers. This contract then locks the discovered assignees in the same
    deterministic identity order as the employee commands, rechecks that each
    one still references the source center and is still working, moves the
    current reference to the target (or to unassigned), and bumps the employee
    version. No commit happens here: the outermost application service owns
    the transaction and deletes the source center afterwards.
    """
    employee_ids = list_working_cost_reference_employee_ids(
        session=session, cost_center_id=source_cost_center_id
    )
    migrated: list[Employee] = []
    for employee_id in sorted(employee_ids, key=lambda value: value.hex):
        employee = session.exec(
            select(Employee)
            .where(Employee.id == employee_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).one_or_none()
        if employee is None or employee.cost_center_id != source_cost_center_id:
            raise EmployeeCostReferenceChanged
        if employee.status == EmployeeStatus.TERMINATED:
            # A terminated assignee is a frozen snapshot reference now; it
            # must block the source center's deletion instead of migrating.
            raise EmployeeCostReferenceNotWorking
        employee.cost_center_id = target_cost_center_id
        employee.version += 1
        session.add(employee)
        migrated.append(employee)
    return migrated
