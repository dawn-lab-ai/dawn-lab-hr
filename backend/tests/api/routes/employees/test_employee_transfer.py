import pytest
from fastapi.testclient import TestClient
from httpx import Response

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


def transfer_employee(
    client: TestClient,
    headers: dict[str, str],
    employee: dict[str, object],
    target: tuple[dict[str, object], dict[str, object], dict[str, object]],
    **overrides: object,
) -> Response:
    company, department, position = target
    payload: dict[str, object] = {
        "company_id": str(company["id"]),
        "department_id": str(department["id"]),
        "position_id": str(position["id"]),
        "supervisor_id": None,
        "version": employee["version"],
    }
    payload.update(overrides)
    return client.post(
        f"{EMPLOYEES_URL}{employee['id']}/transfer", headers=headers, json=payload
    )


def test_transfer_replaces_administrative_assignment_and_preserves_current_values(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-SOURCE"
    )
    target = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-TARGET"
    )
    target_company, _, _ = target
    target_supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        target,
        code="TRANSFER-TARGET-SUPERVISOR",
        status="probation",
    ).json()
    cost_company = create_company(
        client, normal_user_token_headers, "TRANSFER-COST-COMPANY"
    )
    cost_center = create_cost_center(
        client,
        normal_user_token_headers,
        str(cost_company["id"]),
        "TRANSFER-COST",
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        source,
        code="TRANSFER-EMPLOYEE",
        status="active",
        hire_date="2026-02-03",
        cost_center_id=cost_center["id"],
    ).json()
    deactivated_cost = client.post(
        f"{COST_CENTERS_URL}{cost_center['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": cost_center["version"]},
    )
    assert deactivated_cost.status_code == 200, deactivated_cost.text

    response = transfer_employee(
        client,
        normal_user_token_headers,
        employee,
        target,
        supervisor_id=target_supervisor["id"],
    )

    assert response.status_code == 200, response.text
    transferred = response.json()
    assert transferred["id"] == employee["id"]
    assert transferred["code"] == employee["code"]
    assert transferred["status"] == "active"
    assert transferred["hire_date"] == "2026-02-03"
    assert transferred["termination_date"] is None
    assert transferred["company"] == target_company
    assert transferred["department"] == target[1]
    assert transferred["position"] == target[2]
    assert transferred["supervisor"]["id"] == target_supervisor["id"]
    assert transferred["cost_center"]["id"] == cost_center["id"]
    assert transferred["cost_center"]["company_id"] == cost_company["id"]
    assert transferred["cost_center"]["is_active"] is False
    assert transferred["version"] == employee["version"] + 1
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    )
    assert current.status_code == 200, current.text
    assert current.json() == transferred


def test_cross_company_transfer_does_not_accept_same_company_as_target(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-SAME-COMPANY"
    )
    employee = onboard_employee(
        client, normal_user_token_headers, source, code="TRANSFER-SAME-COMPANY-EMP"
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    before = client.get(employee_url, headers=normal_user_token_headers).json()

    response = transfer_employee(client, normal_user_token_headers, employee, source)

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_TRANSFER_SAME_COMPANY"
    assert client.get(employee_url, headers=normal_user_token_headers).json() == before


@pytest.mark.parametrize("handover", ["direct_report", "department", "cost_center"])
def test_transfer_requires_prior_independent_handover_without_changing_relations(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    handover: str,
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code=f"HANDOVER-{handover}-SOURCE"
    )
    target = create_administrative_assignment(
        client, normal_user_token_headers, company_code=f"HANDOVER-{handover}-TARGET"
    )
    source_company, source_department, _ = source
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        source,
        code=f"HANDOVER-{handover}-EMPLOYEE",
        status="active",
    ).json()
    direct_report = None
    cost_center = None
    manager_url = None
    if handover == "direct_report":
        direct_report = onboard_employee(
            client,
            normal_user_token_headers,
            source,
            code="HANDOVER-DIRECT-REPORT",
            supervisor_id=employee["id"],
        ).json()
    elif handover == "department":
        manager_url = f"{DEPARTMENTS_URL}{source_department['id']}/manager"
    else:
        cost_center = create_cost_center(
            client,
            normal_user_token_headers,
            str(source_company["id"]),
            "HANDOVER-COST-MANAGER",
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
    response = transfer_employee(client, normal_user_token_headers, employee, target)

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

    retry = transfer_employee(client, normal_user_token_headers, employee, target)
    assert retry.status_code == 200, retry.text
    assert retry.json()["company"] == target[0]
