from fastapi import APIRouter, status

from app.administrative import service
from app.administrative.schemas import CompaniesPublic, CompanyCreate, CompanyPublic
from app.api.deps import CurrentUser, SessionDep

router = APIRouter(prefix="/administrative/companies", tags=["administrative"])


@router.post("/", response_model=CompanyPublic, status_code=status.HTTP_201_CREATED)
def create_company(
    *, session: SessionDep, current_user: CurrentUser, company_in: CompanyCreate
) -> CompanyPublic:
    return service.create_company(
        session=session, operator=current_user, company_in=company_in
    )


@router.get("/", response_model=CompaniesPublic)
def read_companies(session: SessionDep, current_user: CurrentUser) -> CompaniesPublic:
    return service.list_companies(session=session, operator=current_user)
