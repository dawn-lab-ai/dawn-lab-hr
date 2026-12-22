"""Consumer-view tests for inclusive reference reads through the contract.

Reads along existing references never silently drop deactivated archives or
terminated employees: the contract returns them with their status, and only
the caller decides to filter. This covers the employee view's disabled
references, batch reads of deactivated archives, and terminated employees
remaining visible with their current code.
"""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlmodel import Session

from app.contracts import (
    find_employee_id_by_code,
    get_department_views,
    get_employee_view,
    get_position_views,
)
from app.employees.models import EmployeeStatus
from tests.api.routes.employees.test_employees import (
    create_administrative_assignment,
    onboard_employee,
)
from tests.contracts.helpers import (
    create_company,
    create_cost_center,
    create_department,
    create_position,
    deactivate_company,
    deactivate_cost_center,
    deactivate_department,
    deactivate_position,
    terminate_employee,
)


def test_employee_view_keeps_disabled_references_with_their_status(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment = create_administrative_assignment(
        client, headers, company_code="CTC-DISABLED"
    )
    company, department, position = assignment
    supervisor = onboard_employee(
        client, headers, assignment, code="CTC-DISABLED-SUPER", status="active"
    ).json()
    cost_company = create_company(client, headers, "CTC-DISABLED-COST-COMPANY")
    cost_center = create_cost_center(
        client, headers, str(cost_company["id"]), "CTC-DISABLED-COST"
    ).json()
    employee = onboard_employee(
        client,
        headers,
        assignment,
        code="CTC-DISABLED-EMP",
        status="active",
        supervisor_id=supervisor["id"],
        cost_center_id=cost_center["id"],
    ).json()

    for deactivate, archive in [
        (deactivate_department, department),
        (deactivate_position, position),
        (deactivate_cost_center, cost_center),
        (deactivate_company, company),
    ]:
        response = deactivate(client, headers, archive)
        assert response.status_code == 200, response.text

    with Session(company_engine) as session:
        view = get_employee_view(session=session, employee_id=uuid.UUID(employee["id"]))

    assert view is not None
    # Every existing reference is still readable, each marked with its state.
    assert view.company.is_active is False
    assert view.department.is_active is False
    assert view.position.is_active is False
    assert view.cost_center is not None
    assert view.cost_center.is_active is False
    assert view.cost_center.company_id == uuid.UUID(cost_company["id"])
    assert view.supervisor is not None
    assert view.supervisor.id == uuid.UUID(supervisor["id"])
    assert view.status == EmployeeStatus.ACTIVE


def test_batch_reads_include_deactivated_archives(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    company = create_company(client, headers, "CTC-BATCH-DISABLED")
    company_id = str(company["id"])
    kept = create_department(client, headers, company_id, "BATCH-KEEP").json()
    disabled = create_department(client, headers, company_id, "BATCH-OFF").json()
    kept_position = create_position(
        client, headers, company_id, "BATCH-KEEP-POS"
    ).json()
    disabled_position = create_position(
        client, headers, company_id, "BATCH-OFF-POS"
    ).json()
    disabled_response = deactivate_department(client, headers, disabled)
    assert disabled_response.status_code == 200, disabled_response.text
    position_response = deactivate_position(client, headers, disabled_position)
    assert position_response.status_code == 200, position_response.text

    with Session(company_engine) as session:
        departments = get_department_views(
            session=session,
            department_ids=[uuid.UUID(kept["id"]), uuid.UUID(disabled["id"])],
        )
        positions = get_position_views(
            session=session,
            position_ids=[
                uuid.UUID(kept_position["id"]),
                uuid.UUID(disabled_position["id"]),
            ],
        )

    assert departments[uuid.UUID(kept["id"])].is_active is True
    assert departments[uuid.UUID(disabled["id"])].is_active is False
    assert positions[uuid.UUID(kept_position["id"])].is_active is True
    assert positions[uuid.UUID(disabled_position["id"])].is_active is False


def test_terminated_employee_stays_visible_and_resolvable(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment = create_administrative_assignment(
        client, headers, company_code="CTC-INCLUSIVE"
    )
    employee = onboard_employee(
        client, headers, assignment, code="CTC-INCLUSIVE-EMP", status="active"
    ).json()
    terminated = terminate_employee(client, headers, employee)
    assert terminated.status_code == 200, terminated.text

    with Session(company_engine) as session:
        resolved = find_employee_id_by_code(session=session, code="CTC-INCLUSIVE-EMP")
        view = get_employee_view(session=session, employee_id=uuid.UUID(employee["id"]))

    assert resolved == uuid.UUID(employee["id"])
    assert view is not None
    assert view.status == EmployeeStatus.TERMINATED
    assert view.termination_date is not None
