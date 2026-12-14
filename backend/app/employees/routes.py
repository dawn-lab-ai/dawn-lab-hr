import uuid

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep
from app.employees import service
from app.employees.schemas import EmployeeCreate, EmployeePublic, EmployeesPublic

router = APIRouter(prefix="/employees", tags=["employees"])


@router.post("/", response_model=EmployeePublic, status_code=status.HTTP_201_CREATED)
def onboard_employee(
    *, session: SessionDep, current_user: CurrentUser, employee_in: EmployeeCreate
) -> EmployeePublic:
    return service.onboard_employee(
        session=session, operator=current_user, employee_in=employee_in
    )


@router.get("/", response_model=EmployeesPublic)
def read_employees(session: SessionDep, current_user: CurrentUser) -> EmployeesPublic:
    return service.list_employees(session=session, operator=current_user)


@router.get("/{employee_id}", response_model=EmployeePublic)
def read_employee(
    employee_id: uuid.UUID, session: SessionDep, current_user: CurrentUser
) -> EmployeePublic:
    return service.get_employee(
        session=session, operator=current_user, employee_id=employee_id
    )
