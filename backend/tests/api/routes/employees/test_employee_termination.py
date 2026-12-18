import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from app.core.config import settings
from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_cost_center,
)
from tests.api.routes.departments.test_departments import DEPARTMENTS_URL
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import create_company


def terminate_employee(
    client: TestClient,
    headers: dict[str, str],
    employee: dict[str, object],
    **overrides: object,
) -> Response:
    payload: dict[str, object] = {
        "termination_date": datetime.now(UTC).date().isoformat(),
        "version": employee["version"],
    }
    payload.update(overrides)
    return client.post(
        f"{EMPLOYEES_URL}{employee['id']}/terminate", headers=headers, json=payload
    )


def test_termination_freezes_last_assignments_and_preserves_hire_date(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TERMINATE-FREEZE"
    )
    company, _, _ = assignment
    supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATE-FREEZE-SUPERVISOR",
    ).json()
    cost_company = create_company(
        client, normal_user_token_headers, "TERMINATE-FREEZE-COST-COMPANY"
    )
    cost_center = create_cost_center(
        client,
        normal_user_token_headers,
        str(cost_company["id"]),
        "TERMINATE-FREEZE-COST",
    ).json()
    today = datetime.now(UTC).date().isoformat()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATE-FREEZE-EMPLOYEE",
        status="active",
        hire_date=today,
        supervisor_id=supervisor["id"],
        cost_center_id=cost_center["id"],
    ).json()

    response = terminate_employee(client, normal_user_token_headers, employee)

    assert response.status_code == 200, response.text
    terminated = response.json()
    assert terminated["id"] == employee["id"]
    assert terminated["code"] == employee["code"]
    assert terminated["status"] == "terminated"
    assert terminated["hire_date"] == today
    assert terminated["termination_date"] == today
    assert terminated["company"] == company
    assert terminated["department"] == employee["department"]
    assert terminated["position"] == employee["position"]
    assert terminated["supervisor"] == employee["supervisor"]
    assert terminated["cost_center"] == employee["cost_center"]
    assert terminated["version"] == employee["version"] + 1
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    )
    assert current.status_code == 200, current.text
    assert current.json() == terminated


def test_termination_date_cannot_precede_current_hire_date(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TERMINATE-BEFORE-HIRE"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATE-BEFORE-HIRE-EMPLOYEE",
        hire_date="2026-02-03",
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    before = client.get(employee_url, headers=normal_user_token_headers).json()

    response = terminate_employee(
        client,
        normal_user_token_headers,
        employee,
        termination_date="2026-02-02",
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == (
        "EMPLOYEE_TERMINATION_DATE_BEFORE_HIRE"
    )
    assert client.get(employee_url, headers=normal_user_token_headers).json() == before


def test_termination_date_cannot_follow_application_processing_date(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TERMINATE-FUTURE"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATE-FUTURE-EMPLOYEE",
        hire_date="2026-02-03",
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    before = client.get(employee_url, headers=normal_user_token_headers).json()
    tomorrow = (datetime.now(UTC).date() + timedelta(days=1)).isoformat()

    response = terminate_employee(
        client, normal_user_token_headers, employee, termination_date=tomorrow
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == ("EMPLOYEE_TERMINATION_DATE_IN_FUTURE")
    assert client.get(employee_url, headers=normal_user_token_headers).json() == before


@pytest.mark.parametrize("handover", ["direct_report", "department", "cost_center"])
def test_termination_requires_prior_independent_handover_without_cascading(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    handover: str,
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code=f"TERMINATE-{handover}"
    )
    company, department, _ = assignment
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code=f"TERMINATE-{handover}-EMPLOYEE",
        status="active",
    ).json()
    direct_report = None
    cost_center = None
    manager_url = None
    if handover == "direct_report":
        direct_report = onboard_employee(
            client,
            normal_user_token_headers,
            assignment,
            code="TERMINATE-CURRENT-REPORT",
            supervisor_id=employee["id"],
        ).json()
    elif handover == "department":
        manager_url = f"{DEPARTMENTS_URL}{department['id']}/manager"
    else:
        cost_center = create_cost_center(
            client,
            normal_user_token_headers,
            str(company["id"]),
            "TERMINATE-COST-MANAGER",
        ).json()
        manager_url = f"{COST_CENTERS_URL}{cost_center['id']}/manager"
    if manager_url is not None:
        assigned = client.post(
            manager_url,
            headers=normal_user_token_headers,
            json={"manager_id": employee["id"], "version": 1},
        )
        assert assigned.status_code == 200, assigned.text

    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    before = client.get(employee_url, headers=normal_user_token_headers).json()
    response = terminate_employee(client, normal_user_token_headers, employee)

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_HANDOVER_INCOMPLETE"
    assert client.get(employee_url, headers=normal_user_token_headers).json() == before
    if direct_report is not None:
        report_url = f"{EMPLOYEES_URL}{direct_report['id']}"
        current_report = client.get(report_url, headers=normal_user_token_headers)
        assert current_report.json()["supervisor"]["id"] == employee["id"]
        handed_over = client.patch(
            report_url,
            headers=normal_user_token_headers,
            json={"supervisor_id": None, "version": direct_report["version"]},
        )
        assert handed_over.status_code == 200, handed_over.text
    else:
        assert manager_url is not None
        owner_url = manager_url.removesuffix("/manager")
        current_owner = client.get(owner_url, headers=normal_user_token_headers)
        assert current_owner.json()["manager_id"] == employee["id"]
        handed_over = client.post(
            manager_url,
            headers=normal_user_token_headers,
            json={"manager_id": None, "version": current_owner.json()["version"]},
        )
        assert handed_over.status_code == 200, handed_over.text
        assert handed_over.json()["manager_id"] is None

    retry = terminate_employee(client, normal_user_token_headers, employee)
    assert retry.status_code == 200, retry.text
    assert retry.json()["status"] == "terminated"


def test_probation_and_unassigned_snapshot_do_not_block_later_supervisor_termination(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TERMINATE-SNAPSHOT-REPORT"
    )
    supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATE-SNAPSHOT-SUPERVISOR",
        status="active",
    ).json()
    report = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATE-SNAPSHOT-PROBATION",
        status="probation",
        supervisor_id=supervisor["id"],
        cost_center_id=None,
    ).json()

    terminated_report = terminate_employee(client, normal_user_token_headers, report)

    assert terminated_report.status_code == 200, terminated_report.text
    frozen_report = terminated_report.json()
    assert frozen_report["status"] == "terminated"
    assert frozen_report["cost_center"] is None
    assert frozen_report["supervisor"]["id"] == supervisor["id"]

    terminated_supervisor = terminate_employee(
        client, normal_user_token_headers, supervisor
    )
    assert terminated_supervisor.status_code == 200, terminated_supervisor.text
    report_url = f"{EMPLOYEES_URL}{report['id']}"
    current_report = client.get(report_url, headers=normal_user_token_headers).json()
    assert current_report == {
        **frozen_report,
        "supervisor": {
            **frozen_report["supervisor"],
            "status": "terminated",
        },
    }

    supervisor_url = f"{EMPLOYEES_URL}{supervisor['id']}"
    frozen_supervisor = client.get(
        supervisor_url, headers=normal_user_token_headers
    ).json()
    repeated = terminate_employee(
        client, normal_user_token_headers, terminated_supervisor.json()
    )
    assert repeated.status_code == 409, repeated.text
    assert repeated.json()["detail"]["code"] == "EMPLOYEE_NOT_WORKING"
    assert client.get(supervisor_url, headers=normal_user_token_headers).json() == (
        frozen_supervisor
    )


def test_termination_command_requires_only_date_and_current_version(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TERMINATE-SCHEMA"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATE-SCHEMA-EMPLOYEE",
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    before = client.get(employee_url, headers=normal_user_token_headers).json()
    payload = {
        "termination_date": datetime.now(UTC).date().isoformat(),
        "version": employee["version"],
    }

    for required_field in ["termination_date", "version"]:
        invalid = {**payload}
        invalid.pop(required_field)
        rejected = client.post(
            f"{employee_url}/terminate", headers=normal_user_token_headers, json=invalid
        )
        assert rejected.status_code == 422, (required_field, rejected.text)
        assert client.get(employee_url, headers=normal_user_token_headers).json() == (
            before
        )

    for forbidden_field, value in {
        "status": "terminated",
        "hire_date": "2026-01-01",
        "company_id": str(employee["company"]["id"]),
        "department_id": str(employee["department"]["id"]),
        "position_id": str(employee["position"]["id"]),
        "supervisor_id": None,
        "cost_center_id": None,
        "id": str(uuid.uuid7()),
    }.items():
        rejected = client.post(
            f"{employee_url}/terminate",
            headers=normal_user_token_headers,
            json={**payload, forbidden_field: value},
        )
        assert rejected.status_code == 422, (forbidden_field, rejected.text)
        assert client.get(employee_url, headers=normal_user_token_headers).json() == (
            before
        )


def test_terminated_snapshot_keeps_archive_delete_protection(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TERMINATE-DELETE-SNAPSHOT"
    )
    company, department, position = assignment
    cost_center = create_cost_center(
        client,
        normal_user_token_headers,
        str(company["id"]),
        "TERMINATE-DELETE-SNAPSHOT-COST",
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATE-DELETE-SNAPSHOT-EMPLOYEE",
        cost_center_id=cost_center["id"],
    ).json()
    terminated = terminate_employee(client, normal_user_token_headers, employee)
    assert terminated.status_code == 200, terminated.text

    cases = [
        (
            f"{settings.API_V1_STR}/administrative/companies/{company['id']}",
            "ADMIN_ORG_COMPANY_DELETE_PROTECTED",
        ),
        (
            f"{settings.API_V1_STR}/administrative/departments/{department['id']}",
            "ADMIN_ORG_DEPARTMENT_DELETE_PROTECTED",
        ),
        (
            f"{settings.API_V1_STR}/positions/{position['id']}",
            "POSITION_DELETE_PROTECTED",
        ),
        (
            f"{COST_CENTERS_URL}{cost_center['id']}",
            "COST_CENTER_DELETE_PROTECTED",
        ),
    ]
    for url, error_code in cases:
        protected = client.request(
            "DELETE", url, headers=normal_user_token_headers, json={"version": 1}
        )
        assert protected.status_code == 409, protected.text
        assert protected.json()["detail"]["code"] == error_code
    current_company = client.get(
        f"{settings.API_V1_STR}/administrative/companies/{company['id']}",
        headers=normal_user_token_headers,
    )
    assert current_company.status_code == 200, current_company.text
    assert current_company.json() == company
    current_employee = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    )
    assert current_employee.json() == terminated.json()
