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
from app.administrative.models import Company, CompanyCodeReservation, Department
from app.administrative.schemas import (
    CompaniesPublic,
    CompanyCodeCorrection,
    CompanyCommand,
    CompanyCreate,
    CompanyPublic,
    CompanyUpdate,
)
from app.cost_centers.models import CostCenter
from app.employees.models import Employee
from app.models import User
from app.positions.models import Position


class CompanyCodeConflict(Exception):
    pass


class CompanyNotFound(Exception):
    pass


class CompanyVersionConflict(Exception):
    pass


class CompanyDeleteProtected(Exception):
    pass


class CompanyInactive(Exception):
    pass


def _get_company_for_update(*, session: Session, company_id: uuid.UUID) -> Company:
    company = session.exec(
        select(Company).where(Company.id == company_id).with_for_update()
    ).one_or_none()
    if company is None:
        raise CompanyNotFound
    return company


def get_company(
    *, session: Session, operator: User, company_id: uuid.UUID
) -> CompanyPublic:
    company = session.get(Company, company_id)
    if company is None:
        raise CompanyNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.COMPANY,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(company_id=company.id),
    )
    return CompanyPublic.model_validate(company)


def update_company(
    *,
    session: Session,
    operator: User,
    company_id: uuid.UUID,
    company_in: CompanyUpdate,
) -> CompanyPublic:
    company = _get_company_for_update(session=session, company_id=company_id)
    authorize(
        operator=operator,
        resource=AdministrativeResource.COMPANY,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=company.id),
    )
    if company.version != company_in.version:
        raise CompanyVersionConflict
    company.name = company_in.name
    company.version += 1
    try:
        session.add(company)
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(company)
    return CompanyPublic.model_validate(company)


def delete_company(
    *,
    session: Session,
    operator: User,
    company_id: uuid.UUID,
    command_in: CompanyCommand,
) -> None:
    company = _get_company_for_update(session=session, company_id=company_id)
    authorize(
        operator=operator,
        resource=AdministrativeResource.COMPANY,
        action=AdministrativeAction.DELETE,
        context=AdministrativeContext(company_id=company.id),
    )
    if company.version != command_in.version:
        raise CompanyVersionConflict
    # Deterministic pre-checks keep ordinary failures explicit; restrict
    # foreign keys stay as the backstop against parallel assignments.
    # Employees keep company_id as frozen termination snapshots, so one
    # existence query covers current and snapshot administrative references.
    department = session.exec(
        select(Department.id).where(Department.company_id == company.id).limit(1)
    ).first()
    if department is not None:
        raise CompanyDeleteProtected
    position = session.exec(
        select(Position.id).where(Position.company_id == company.id).limit(1)
    ).first()
    if position is not None:
        raise CompanyDeleteProtected
    cost_center = session.exec(
        select(CostCenter.id).where(CostCenter.company_id == company.id).limit(1)
    ).first()
    if cost_center is not None:
        raise CompanyDeleteProtected
    employee = session.exec(
        select(Employee.id).where(Employee.company_id == company.id).limit(1)
    ).first()
    if employee is not None:
        raise CompanyDeleteProtected
    try:
        session.delete(company)
        session.commit()
    except IntegrityError:
        session.rollback()
        raise CompanyDeleteProtected
    except Exception:
        session.rollback()
        raise


def set_company_active(
    *,
    session: Session,
    operator: User,
    company_id: uuid.UUID,
    command_in: CompanyCommand,
    is_active: bool,
) -> CompanyPublic:
    company = _get_company_for_update(session=session, company_id=company_id)
    authorize(
        operator=operator,
        resource=AdministrativeResource.COMPANY,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=company.id),
    )
    if company.version != command_in.version:
        raise CompanyVersionConflict
    company.is_active = is_active
    company.version += 1
    try:
        session.add(company)
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(company)
    return CompanyPublic.model_validate(company)


def lock_company_for_command(
    *, session: Session, company_id: uuid.UUID
) -> CompanyPublic:
    """Lock a company graph without imposing new-assignment availability."""
    company = _get_company_for_update(session=session, company_id=company_id)
    return CompanyPublic.model_validate(company)


def require_active_company_for_assignment(
    *, session: Session, company_id: uuid.UUID
) -> CompanyPublic:
    """Lock and validate a company in the caller's new-assignment transaction."""
    company = _get_company_for_update(session=session, company_id=company_id)
    if not company.is_active:
        raise CompanyInactive
    return CompanyPublic.model_validate(company)


def get_company_by_code(
    *, session: Session, operator: User, code: str
) -> CompanyPublic:
    code_key = code_comparison_key(code)
    company = session.exec(
        select(Company).where(Company.code_key == code_key)
    ).one_or_none()
    if company is None:
        raise CompanyNotFound
    authorize(
        operator=operator,
        resource=AdministrativeResource.COMPANY,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(company_id=company.id),
    )
    return CompanyPublic.model_validate(company)


def correct_company_code(
    *,
    session: Session,
    operator: User,
    company_id: uuid.UUID,
    correction_in: CompanyCodeCorrection,
) -> CompanyPublic:
    company = _get_company_for_update(session=session, company_id=company_id)
    authorize(
        operator=operator,
        resource=AdministrativeResource.COMPANY,
        action=AdministrativeAction.UPDATE,
        context=AdministrativeContext(company_id=company.id),
    )
    if company.version != correction_in.version:
        raise CompanyVersionConflict

    code = normalize_code(correction_in.code)
    code_key = code_comparison_key(code)
    if code_key != company.code_key:
        if session.get(CompanyCodeReservation, code_key) is not None:
            raise CompanyCodeConflict
        session.add(CompanyCodeReservation(code_key=code_key))
    company.code = code
    company.code_key = code_key
    company.version += 1
    try:
        session.add(company)
        session.commit()
    except IntegrityError:
        session.rollback()
        raise CompanyCodeConflict
    except Exception:
        session.rollback()
        raise
    session.refresh(company)
    return CompanyPublic.model_validate(company)


def create_company(
    *, session: Session, operator: User, company_in: CompanyCreate
) -> CompanyPublic:
    authorize(
        operator=operator,
        resource=AdministrativeResource.COMPANY,
        action=AdministrativeAction.CREATE,
        context=AdministrativeContext(),
    )
    code = normalize_code(company_in.code)
    code_key = code_comparison_key(code)
    if session.get(CompanyCodeReservation, code_key) is not None:
        raise CompanyCodeConflict

    company = Company(code=code, code_key=code_key, name=company_in.name)
    try:
        # The application service is the sole owner of this business transaction.
        # Neither the current-code row nor its permanent reservation can commit alone.
        session.add(CompanyCodeReservation(code_key=code_key))
        session.add(company)
        session.commit()
    except IntegrityError:
        session.rollback()
        raise CompanyCodeConflict
    except Exception:
        session.rollback()
        raise
    session.refresh(company)
    return CompanyPublic.model_validate(company)


def _compare_company_codes(left: Company, right: Company) -> int:
    return compare_natural_codes(left.code_key, right.code_key)


def list_companies(*, session: Session, operator: User) -> CompaniesPublic:
    authorize(
        operator=operator,
        resource=AdministrativeResource.COMPANY,
        action=AdministrativeAction.READ,
        context=AdministrativeContext(),
    )
    companies = session.exec(select(Company)).all()
    companies = sorted(companies, key=cmp_to_key(_compare_company_codes))
    data = [CompanyPublic.model_validate(company) for company in companies]
    return CompaniesPublic(data=data, count=len(data))
