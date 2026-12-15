import uuid

from sqlmodel import Session, SQLModel, select

from app.employees.models import Employee, EmployeeStatus


class EmployeeResponsibilityPublic(SQLModel):
    id: uuid.UUID
    code: str
    name: str
    status: EmployeeStatus


class EmployeeResponsibilityNotFound(Exception):
    pass


class EmployeeResponsibilityCompanyMismatch(Exception):
    pass


class EmployeeResponsibilityNotWorking(Exception):
    pass


class EmployeeResponsibilityConflict(Exception):
    pass


def _validate_responsibility_company(
    employee: Employee | None, *, company_id: uuid.UUID
) -> Employee:
    if employee is None:
        raise EmployeeResponsibilityNotFound
    if employee.company_id != company_id:
        raise EmployeeResponsibilityCompanyMismatch
    return employee


def _validate_responsibility(
    employee: Employee | None, *, company_id: uuid.UUID
) -> None:
    employee = _validate_responsibility_company(employee, company_id=company_id)
    if employee.status not in {EmployeeStatus.PROBATION, EmployeeStatus.ACTIVE}:
        raise EmployeeResponsibilityNotWorking


def validate_employee_responsibility_company(
    *, session: Session, employee_id: uuid.UUID, company_id: uuid.UUID
) -> None:
    """Reject a foreign target before the caller acquires its company lock."""
    _validate_responsibility_company(
        session.get(Employee, employee_id), company_id=company_id
    )


def lock_employee_responsibility(
    *, session: Session, employee_id: uuid.UUID, company_id: uuid.UUID
) -> None:
    """Serialize target changes and recheck current responsibility eligibility."""
    _validate_responsibility(session.get(Employee, employee_id), company_id=company_id)
    employee = session.exec(
        select(Employee)
        .where(Employee.id == employee_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()
    _validate_responsibility(employee, company_id=company_id)


def get_employee_responsibility(
    *, session: Session, employee_id: uuid.UUID
) -> EmployeeResponsibilityPublic | None:
    employee = session.get(Employee, employee_id)
    if employee is None:
        return None
    return EmployeeResponsibilityPublic.model_validate(employee)
