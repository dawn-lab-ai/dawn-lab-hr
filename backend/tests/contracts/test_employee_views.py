"""Consumer-view tests for employee current-view reads through the contract.

A downstream module reads single and batch current views by internal
identity. The view carries identity, current code, name, status, the current
or most recent date pair, the administrative attribution, the direct
supervisor, and the cost attribution with display values. A terminated
employee reads back the frozen termination snapshot; after re-onboarding the
same identity reads back the overwritten new current values, and no
point-in-time reconstruction exists.
"""

import uuid
from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlmodel import Session

from app.contracts import get_employee_view, get_employee_views
from app.employees.models import EmployeeStatus
from tests.api.routes.employees.test_employees import (
    create_administrative_assignment,
    onboard_employee,
)
from tests.contracts.helpers import (
    create_company,
    create_cost_center,
    rehire_employee,
    terminate_employee,
)


def _cross_company_employee(
    client: TestClient,
    headers: dict[str, str],
    *,
    company_code: str,
    code: str,
    status: str = "active",
    hire_date: str = "2026-01-01",
) -> tuple[dict[str, object], dict[str, object], dict[str, object], dict[str, object]]:
    """Onboard one employee with an active supervisor and a cross-company cost center."""
    assignment = create_administrative_assignment(
        client, headers, company_code=company_code
    )
    supervisor = onboard_employee(
        client, headers, assignment, code=f"{code}-SUPER", status="active"
    ).json()
    cost_company = create_company(client, headers, f"{company_code}-COST-COMPANY")
    cost_center = create_cost_center(
        client, headers, str(cost_company["id"]), f"{code}-COST"
    ).json()
    employee = onboard_employee(
        client,
        headers,
        assignment,
        code=code,
        status=status,
        hire_date=hire_date,
        supervisor_id=supervisor["id"],
        cost_center_id=cost_center["id"],
    ).json()
    return assignment, supervisor, cost_center, employee


def test_single_read_returns_the_full_current_view(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment, supervisor, cost_center, employee = _cross_company_employee(
        client, headers, company_code="CTC-VIEW", code="CTC-VIEW-EMP"
    )
    company, department, position = assignment

    with Session(company_engine) as session:
        view = get_employee_view(session=session, employee_id=uuid.UUID(employee["id"]))

    assert view is not None
    assert view.model_dump() == {
        "id": uuid.UUID(employee["id"]),
        "code": "CTC-VIEW-EMP",
        "name": "林岚",
        "status": EmployeeStatus.ACTIVE,
        "hire_date": date(2026, 1, 1),
        "termination_date": None,
        "company": {
            "id": uuid.UUID(company["id"]),
            "code": "CTC-VIEW",
            "name": "远川科技",
            "is_active": True,
        },
        "department": {
            "id": uuid.UUID(department["id"]),
            "company_id": uuid.UUID(company["id"]),
            "code": "DEPT-EMP",
            "name": "研发部",
            "parent_id": None,
            "is_active": True,
        },
        "position": {
            "id": uuid.UUID(position["id"]),
            "company_id": uuid.UUID(company["id"]),
            "code": "POS-EMP",
            "name": "产品负责人",
            "is_active": True,
        },
        "supervisor": {
            "id": uuid.UUID(supervisor["id"]),
            "code": "CTC-VIEW-EMP-SUPER",
            "name": "林岚",
            "status": EmployeeStatus.ACTIVE,
        },
        "cost_center": {
            "id": uuid.UUID(cost_center["id"]),
            "company_id": uuid.UUID(cost_center["company_id"]),
            "code": "CTC-VIEW-EMP-COST",
            "name": "研发成本",
            "is_active": True,
        },
    }


def test_cost_attribution_may_belong_to_any_group_company(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment, _, cost_center, employee = _cross_company_employee(
        client, headers, company_code="CTC-CROSS", code="CTC-CROSS-EMP"
    )
    company, _, _ = assignment

    with Session(company_engine) as session:
        view = get_employee_view(session=session, employee_id=uuid.UUID(employee["id"]))

    assert view is not None
    assert view.company.id == uuid.UUID(company["id"])
    # Administrative and cost attribution stay decoupled across companies.
    assert view.cost_center is not None
    assert view.cost_center.company_id == uuid.UUID(cost_center["company_id"])
    assert view.cost_center.company_id != view.company.id


def test_batch_read_maps_found_identities_and_skips_unknown_ones(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment = create_administrative_assignment(
        client, headers, company_code="CTC-BATCH"
    )
    first = onboard_employee(client, headers, assignment, code="CTC-BATCH-1").json()
    second = onboard_employee(client, headers, assignment, code="CTC-BATCH-2").json()
    first_id = uuid.UUID(first["id"])
    second_id = uuid.UUID(second["id"])

    with Session(company_engine) as session:
        views = get_employee_views(
            session=session,
            employee_ids=[first_id, uuid.uuid7(), second_id, first_id],
        )
        empty = get_employee_views(session=session, employee_ids=[])

    # Input order without duplicates; unknown identities are simply absent.
    assert list(views) == [first_id, second_id]
    assert views[first_id].code == "CTC-BATCH-1"
    assert views[second_id].code == "CTC-BATCH-2"
    assert empty == {}


def test_single_read_of_an_unknown_identity_returns_none(
    company_engine: Engine,
) -> None:
    with Session(company_engine) as session:
        view = get_employee_view(session=session, employee_id=uuid.uuid7())

    assert view is None


def test_terminated_employee_reads_back_the_frozen_snapshot(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment, supervisor, cost_center, employee = _cross_company_employee(
        client, headers, company_code="CTC-FROZEN", code="CTC-FROZEN-EMP"
    )
    company, department, position = assignment
    terminated = terminate_employee(
        client, headers, employee, termination_date="2026-02-03"
    )
    assert terminated.status_code == 200, terminated.text

    with Session(company_engine) as session:
        view = get_employee_view(session=session, employee_id=uuid.UUID(employee["id"]))

    assert view is not None
    assert view.model_dump() == {
        "id": uuid.UUID(employee["id"]),
        "code": "CTC-FROZEN-EMP",
        "name": "林岚",
        "status": EmployeeStatus.TERMINATED,
        "hire_date": date(2026, 1, 1),
        "termination_date": date(2026, 2, 3),
        "company": {
            "id": uuid.UUID(company["id"]),
            "code": "CTC-FROZEN",
            "name": "远川科技",
            "is_active": True,
        },
        "department": {
            "id": uuid.UUID(department["id"]),
            "company_id": uuid.UUID(company["id"]),
            "code": "DEPT-EMP",
            "name": "研发部",
            "parent_id": None,
            "is_active": True,
        },
        "position": {
            "id": uuid.UUID(position["id"]),
            "company_id": uuid.UUID(company["id"]),
            "code": "POS-EMP",
            "name": "产品负责人",
            "is_active": True,
        },
        "supervisor": {
            "id": uuid.UUID(supervisor["id"]),
            "code": "CTC-FROZEN-EMP-SUPER",
            "name": "林岚",
            "status": EmployeeStatus.ACTIVE,
        },
        "cost_center": {
            "id": uuid.UUID(cost_center["id"]),
            "company_id": uuid.UUID(cost_center["company_id"]),
            "code": "CTC-FROZEN-EMP-COST",
            "name": "研发成本",
            "is_active": True,
        },
    }


def test_frozen_snapshot_shows_a_terminated_supervisor_with_status(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment = create_administrative_assignment(
        client, headers, company_code="CTC-SNAP-SUPER"
    )
    supervisor = onboard_employee(
        client, headers, assignment, code="CTC-SNAP-SUPER-1", status="active"
    ).json()
    employee = onboard_employee(
        client,
        headers,
        assignment,
        code="CTC-SNAP-EMP",
        status="active",
        supervisor_id=supervisor["id"],
    ).json()
    # The subordinate leaves first; the supervisor may then leave too, and
    # the frozen snapshot keeps showing that terminated supervisor.
    first_leaver = terminate_employee(client, headers, employee)
    assert first_leaver.status_code == 200, first_leaver.text
    supervisor_leaver = terminate_employee(client, headers, supervisor)
    assert supervisor_leaver.status_code == 200, supervisor_leaver.text

    with Session(company_engine) as session:
        view = get_employee_view(session=session, employee_id=uuid.UUID(employee["id"]))

    assert view is not None
    assert view.supervisor is not None
    assert view.supervisor.id == uuid.UUID(supervisor["id"])
    assert view.supervisor.status == EmployeeStatus.TERMINATED


def test_rehire_overwrites_the_current_values_for_the_same_identity(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment, supervisor, cost_center, employee = _cross_company_employee(
        client, headers, company_code="CTC-REHIRE", code="CTC-REHIRE-EMP"
    )
    old_company, _, _ = assignment
    terminated = terminate_employee(
        client, headers, employee, termination_date="2026-02-03"
    )
    assert terminated.status_code == 200, terminated.text

    target = create_administrative_assignment(
        client, headers, company_code="CTC-REHIRE-TARGET"
    )
    target_company, target_department, target_position = target
    new_supervisor = onboard_employee(
        client, headers, target, code="CTC-REHIRE-NEW-SUPER", status="active"
    ).json()
    new_cost_center = create_cost_center(
        client, headers, str(target_company["id"]), "CTC-REHIRE-NEW-COST"
    ).json()
    rehired = rehire_employee(
        client,
        headers,
        terminated.json(),
        target,
        status="probation",
        hire_date="2026-03-01",
        supervisor_id=new_supervisor["id"],
        cost_assignment="change",
        cost_center_id=new_cost_center["id"],
    )
    assert rehired.status_code == 200, rehired.text

    with Session(company_engine) as session:
        view = get_employee_view(session=session, employee_id=uuid.UUID(employee["id"]))

    assert view is not None
    # Same internal identity and code, entirely overwritten current values.
    assert view.id == uuid.UUID(employee["id"])
    assert view.code == "CTC-REHIRE-EMP"
    assert view.status == EmployeeStatus.PROBATION
    assert view.hire_date == date(2026, 3, 1)
    assert view.termination_date is None
    assert view.company.id == uuid.UUID(target_company["id"])
    assert view.company.id != uuid.UUID(old_company["id"])
    assert view.department.id == uuid.UUID(target_department["id"])
    assert view.position.id == uuid.UUID(target_position["id"])
    assert view.supervisor is not None
    assert view.supervisor.id == uuid.UUID(new_supervisor["id"])
    assert view.cost_center is not None
    assert view.cost_center.id == uuid.UUID(new_cost_center["id"])
    assert view.cost_center.id != uuid.UUID(cost_center["id"])
