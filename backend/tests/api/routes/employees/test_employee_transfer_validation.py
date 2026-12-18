import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from tests.api.routes.departments.test_departments import DEPARTMENTS_URL
from tests.api.routes.employees.test_employee_transfer import transfer_employee
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import COMPANIES_URL, POSITIONS_URL


def terminate_employee_for_fixture(*, company_engine: Engine, employee_id: str) -> None:
    """Seed termination until issue #30 exposes its public lifecycle command.

    Only this otherwise unreachable fixture state uses SQL. Transfer behavior and
    every assertion below stay on the public HTTP API with real PostgreSQL.
    """
    with company_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE employee SET status = 'terminated', "
                "termination_date = hire_date WHERE id = :id"
            ),
            {"id": employee_id},
        )


def test_transfer_command_requires_explicit_targets_and_forbids_other_changes(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-SCHEMA-SOURCE"
    )
    target = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-SCHEMA-TARGET"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        source,
        code="TRANSFER-SCHEMA-EMPLOYEE",
        status="probation",
        hire_date="2026-03-04",
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    before = client.get(employee_url, headers=normal_user_token_headers).json()
    payload = {
        "company_id": target[0]["id"],
        "department_id": target[1]["id"],
        "position_id": target[2]["id"],
        "supervisor_id": None,
        "version": employee["version"],
    }

    for required_field in [
        "company_id",
        "department_id",
        "position_id",
        "supervisor_id",
        "version",
    ]:
        invalid = {**payload}
        invalid.pop(required_field)
        rejected = client.post(
            f"{employee_url}/transfer", headers=normal_user_token_headers, json=invalid
        )
        assert rejected.status_code == 422, (required_field, rejected.text)
        assert client.get(employee_url, headers=normal_user_token_headers).json() == (
            before
        )

    for forbidden_field, value in {
        "cost_center_id": None,
        "status": "terminated",
        "hire_date": "2026-01-01",
        "code": "TRANSFER-NEW-CODE",
        "id": str(uuid.uuid7()),
    }.items():
        rejected = client.post(
            f"{employee_url}/transfer",
            headers=normal_user_token_headers,
            json={**payload, forbidden_field: value},
        )
        assert rejected.status_code == 422, (forbidden_field, rejected.text)
        assert client.get(employee_url, headers=normal_user_token_headers).json() == (
            before
        )

    transferred = client.post(
        f"{employee_url}/transfer", headers=normal_user_token_headers, json=payload
    )
    assert transferred.status_code == 200, transferred.text
    assert transferred.json()["status"] == "probation"
    assert transferred.json()["hire_date"] == "2026-03-04"
    assert transferred.json()["supervisor"] is None


def test_transfer_rejects_inactive_target_company_department_and_position(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-INACTIVE-SOURCE"
    )
    target = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-INACTIVE-TARGET"
    )
    target_company, target_department, target_position = target
    employee = onboard_employee(
        client, normal_user_token_headers, source, code="TRANSFER-INACTIVE-EMPLOYEE"
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    before = client.get(employee_url, headers=normal_user_token_headers).json()

    department_url = f"{DEPARTMENTS_URL}{target_department['id']}"
    deactivated_department = client.post(
        f"{department_url}/deactivate",
        headers=normal_user_token_headers,
        json={"version": target_department["version"]},
    )
    assert deactivated_department.status_code == 200, deactivated_department.text
    rejected = transfer_employee(client, normal_user_token_headers, employee, target)
    assert rejected.status_code == 409, rejected.text
    assert rejected.json()["detail"]["code"] == "EMPLOYEE_DEPARTMENT_INACTIVE"
    assert client.get(employee_url, headers=normal_user_token_headers).json() == before
    reactivated_department = client.post(
        f"{department_url}/reactivate",
        headers=normal_user_token_headers,
        json={"version": deactivated_department.json()["version"]},
    )
    assert reactivated_department.status_code == 200, reactivated_department.text

    position_url = f"{POSITIONS_URL}{target_position['id']}"
    deactivated_position = client.post(
        f"{position_url}/deactivate",
        headers=normal_user_token_headers,
        json={"version": target_position["version"]},
    )
    assert deactivated_position.status_code == 200, deactivated_position.text
    rejected = transfer_employee(client, normal_user_token_headers, employee, target)
    assert rejected.status_code == 409, rejected.text
    assert rejected.json()["detail"]["code"] == "EMPLOYEE_POSITION_INACTIVE"
    assert client.get(employee_url, headers=normal_user_token_headers).json() == before
    reactivated_position = client.post(
        f"{position_url}/reactivate",
        headers=normal_user_token_headers,
        json={"version": deactivated_position.json()["version"]},
    )
    assert reactivated_position.status_code == 200, reactivated_position.text

    deactivated_company = client.post(
        f"{COMPANIES_URL}{target_company['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": target_company["version"]},
    )
    assert deactivated_company.status_code == 200, deactivated_company.text
    rejected = transfer_employee(client, normal_user_token_headers, employee, target)
    assert rejected.status_code == 409, rejected.text
    assert rejected.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_INACTIVE"
    assert client.get(employee_url, headers=normal_user_token_headers).json() == before


def test_transfer_rejects_mismatched_or_ineligible_supervisors_without_changes(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-QUALIFY-SOURCE"
    )
    target = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-QUALIFY-TARGET"
    )
    foreign = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-QUALIFY-FOREIGN"
    )
    employee = onboard_employee(
        client, normal_user_token_headers, source, code="TRANSFER-QUALIFY-EMPLOYEE"
    ).json()
    foreign_supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        source,
        code="TRANSFER-FOREIGN-SUPERVISOR",
        status="active",
    ).json()
    terminated_supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        target,
        code="TRANSFER-TERMINATED-SUPERVISOR",
        status="active",
    ).json()
    terminate_employee_for_fixture(
        company_engine=company_engine, employee_id=str(terminated_supervisor["id"])
    )
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    before = client.get(employee_url, headers=normal_user_token_headers).json()

    cases = [
        (
            {"department_id": foreign[1]["id"]},
            "EMPLOYEE_ADMINISTRATIVE_COMPANY_MISMATCH",
        ),
        ({"position_id": foreign[2]["id"]}, "EMPLOYEE_ADMINISTRATIVE_COMPANY_MISMATCH"),
        (
            {"supervisor_id": foreign_supervisor["id"]},
            "EMPLOYEE_SUPERVISOR_COMPANY_MISMATCH",
        ),
        ({"supervisor_id": employee["id"]}, "EMPLOYEE_SUPERVISOR_CYCLE"),
        (
            {"supervisor_id": terminated_supervisor["id"]},
            "EMPLOYEE_SUPERVISOR_NOT_WORKING",
        ),
        ({"supervisor_id": str(uuid.uuid7())}, "EMPLOYEE_SUPERVISOR_NOT_FOUND"),
    ]
    for overrides, expected_code in cases:
        rejected = transfer_employee(
            client, normal_user_token_headers, employee, target, **overrides
        )
        expected_status = (
            404 if expected_code == "EMPLOYEE_SUPERVISOR_NOT_FOUND" else 409
        )
        assert rejected.status_code == expected_status, (expected_code, rejected.text)
        assert rejected.json()["detail"]["code"] == expected_code
        assert client.get(employee_url, headers=normal_user_token_headers).json() == (
            before
        )


def test_terminated_employee_cannot_transfer_but_terminated_snapshot_does_not_block(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-SNAPSHOT-SOURCE"
    )
    target = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-SNAPSHOT-TARGET"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        source,
        code="TRANSFER-SNAPSHOT-MANAGER",
        status="active",
    ).json()
    direct_report = onboard_employee(
        client,
        normal_user_token_headers,
        source,
        code="TRANSFER-SNAPSHOT-REPORT",
        supervisor_id=employee["id"],
    ).json()
    terminate_employee_for_fixture(
        company_engine=company_engine, employee_id=str(direct_report["id"])
    )
    report_url = f"{EMPLOYEES_URL}{direct_report['id']}"
    frozen_report = client.get(report_url, headers=normal_user_token_headers).json()
    assert frozen_report["status"] == "terminated"
    assert frozen_report["supervisor"]["id"] == employee["id"]

    transferred = transfer_employee(client, normal_user_token_headers, employee, target)
    assert transferred.status_code == 200, transferred.text
    assert transferred.json()["company"] == target[0]
    assert client.get(report_url, headers=normal_user_token_headers).json() == (
        frozen_report
    )

    terminate_employee_for_fixture(
        company_engine=company_engine, employee_id=str(employee["id"])
    )
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    frozen_employee = client.get(employee_url, headers=normal_user_token_headers).json()
    rejected = transfer_employee(
        client,
        normal_user_token_headers,
        transferred.json(),
        source,
    )
    assert rejected.status_code == 409, rejected.text
    assert rejected.json()["detail"]["code"] == "EMPLOYEE_NOT_WORKING"
    assert client.get(employee_url, headers=normal_user_token_headers).json() == (
        frozen_employee
    )


def test_employee_can_transfer_out_of_an_inactive_source_company(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-OLD-INACTIVE"
    )
    target = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-NEW-ACTIVE"
    )
    employee = onboard_employee(
        client, normal_user_token_headers, source, code="TRANSFER-OUT-EMPLOYEE"
    ).json()
    deactivated = client.post(
        f"{COMPANIES_URL}{source[0]['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": source[0]["version"]},
    )
    assert deactivated.status_code == 200, deactivated.text

    response = transfer_employee(client, normal_user_token_headers, employee, target)

    assert response.status_code == 200, response.text
    assert response.json()["company"] == target[0]
