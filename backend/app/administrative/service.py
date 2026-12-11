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
from app.administrative.models import Company, CompanyCodeReservation
from app.administrative.schemas import (
    CompaniesPublic,
    CompanyCreate,
    CompanyPublic,
)
from app.models import User


class CompanyCodeConflict(Exception):
    pass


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
