import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.core.config import settings
from tests.api.routes.cost_centers.test_cost_centers import create_cost_center
from tests.api.routes.departments.test_departments import create_department
from tests.api.routes.employees.test_employees import (
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import create_company


def test_cross_company_department_is_a_conflict_and_does_not_reserve_code(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    other_company = create_company(client, normal_user_token_headers, "OTHER-ADMIN")
    foreign_department = create_department(
        client, normal_user_token_headers, str(other_company["id"]), "FOREIGN-DEPT"
    ).json()

    rejected = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="ROLLBACK-ADMIN",
        department_id=str(foreign_department["id"]),
    )

    assert rejected.status_code == 409, rejected.text
    assert rejected.json()["detail"]["code"] == (
        "EMPLOYEE_ADMINISTRATIVE_COMPANY_MISMATCH"
    )

    accepted = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="rollback-admin",
        status="active",
    )
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()["code"] == "rollback-admin"


def test_inactive_department_and_position_cannot_accept_new_assignment(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, department, position = assignment

    deactivated_department = client.post(
        f"{settings.API_V1_STR}/administrative/departments/"
        f"{department['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": department["version"]},
    )
    assert deactivated_department.status_code == 200, deactivated_department.text
    department_result = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="INACTIVE-DEPARTMENT",
    )
    assert department_result.status_code == 409, department_result.text
    assert department_result.json()["detail"]["code"] == (
        "EMPLOYEE_DEPARTMENT_INACTIVE"
    )

    reactivated_department = client.post(
        f"{settings.API_V1_STR}/administrative/departments/"
        f"{department['id']}/reactivate",
        headers=normal_user_token_headers,
        json={"version": deactivated_department.json()["version"]},
    )
    assert reactivated_department.status_code == 200, reactivated_department.text
    deactivated_position = client.post(
        f"{settings.API_V1_STR}/positions/{position['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": position["version"]},
    )
    assert deactivated_position.status_code == 200, deactivated_position.text
    position_result = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="INACTIVE-POSITION",
    )
    assert position_result.status_code == 409, position_result.text
    assert position_result.json()["detail"]["code"] == "EMPLOYEE_POSITION_INACTIVE"

    inactive_company = client.post(
        f"{settings.API_V1_STR}/administrative/companies/{company['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": company["version"]},
    )
    assert inactive_company.status_code == 200, inactive_company.text
    company_result = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="INACTIVE-COMPANY",
    )
    assert company_result.status_code == 409, company_result.text
    assert company_result.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_INACTIVE"


def test_cross_company_cost_path_and_inactive_cost_targets(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    administrative_company = assignment[0]
    cost_company = create_company(client, normal_user_token_headers, "COST-COMPANY")
    cost_company_id = str(cost_company["id"])
    root = create_cost_center(
        client, normal_user_token_headers, cost_company_id, "COST-ROOT"
    ).json()
    child = create_cost_center(
        client,
        normal_user_token_headers,
        cost_company_id,
        "COST-CHILD",
        parent_id=root["id"],
    ).json()
    deactivated_root = client.post(
        f"{settings.API_V1_STR}/cost-centers/{root['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": root["version"]},
    )
    assert deactivated_root.status_code == 200, deactivated_root.text

    created_response = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CROSS-COST",
        cost_center_id=str(child["id"]),
    )

    assert created_response.status_code == 201, created_response.text
    created = created_response.json()
    assert created["company"]["id"] == administrative_company["id"]
    assert created["cost_center"]["company_id"] == cost_company_id
    assert created["cost_center"]["company_id"] != created["company"]["id"]
    assert created["cost_center"]["is_active"] is True
    assert [node["id"] for node in created["cost_center"]["path"]] == [
        root["id"],
        child["id"],
    ]

    deactivated_child = client.post(
        f"{settings.API_V1_STR}/cost-centers/{child['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": child["version"]},
    )
    assert deactivated_child.status_code == 200, deactivated_child.text
    inactive_center = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="INACTIVE-COST-CENTER",
        cost_center_id=str(child["id"]),
    )
    assert inactive_center.status_code == 409, inactive_center.text
    assert inactive_center.json()["detail"]["code"] == "EMPLOYEE_COST_CENTER_INACTIVE"

    other_center = create_cost_center(
        client, normal_user_token_headers, cost_company_id, "OTHER-COST"
    ).json()
    deactivated_company = client.post(
        f"{settings.API_V1_STR}/administrative/companies/"
        f"{cost_company['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": cost_company["version"]},
    )
    assert deactivated_company.status_code == 200, deactivated_company.text
    inactive_cost_company = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="INACTIVE-COST-COMPANY",
        cost_center_id=str(other_center["id"]),
    )
    assert inactive_cost_company.status_code == 409, inactive_cost_company.text
    assert inactive_cost_company.json()["detail"]["code"] == (
        "ADMIN_ORG_COMPANY_INACTIVE"
    )


def test_probation_supervisor_is_valid_but_missing_or_cross_company_is_rejected(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="SUPERVISOR-PROBATION",
        name="试用期上级",
        status="probation",
    ).json()

    created_response = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="SUBORDINATE-VALID",
        supervisor_id=supervisor["id"],
    )
    assert created_response.status_code == 201, created_response.text
    assert created_response.json()["supervisor"] == {
        "id": supervisor["id"],
        "code": "SUPERVISOR-PROBATION",
        "name": "试用期上级",
        "status": "probation",
    }

    other_assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="OTHER-SUPERVISOR"
    )
    foreign_supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        other_assignment,
        code="FOREIGN-SUPERVISOR",
    ).json()
    cross_company = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="SUBORDINATE-CROSS-COMPANY",
        supervisor_id=foreign_supervisor["id"],
    )
    assert cross_company.status_code == 409, cross_company.text
    assert cross_company.json()["detail"]["code"] == (
        "EMPLOYEE_SUPERVISOR_COMPANY_MISMATCH"
    )

    missing = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="SUBORDINATE-MISSING-SUPERVISOR",
        supervisor_id=str(uuid.uuid7()),
    )
    assert missing.status_code == 404, missing.text
    assert missing.json()["detail"]["code"] == "EMPLOYEE_SUPERVISOR_NOT_FOUND"


def test_future_hire_date_is_a_conflict_and_does_not_reserve_code(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    tomorrow = (datetime.now(UTC).date() + timedelta(days=1)).isoformat()

    rejected = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="FUTURE-HIRE",
        hire_date=tomorrow,
    )

    assert rejected.status_code == 409, rejected.text
    assert rejected.json()["detail"]["code"] == "EMPLOYEE_HIRE_DATE_IN_FUTURE"
    accepted = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="future-hire",
        hire_date=datetime.now(UTC).date().isoformat(),
    )
    assert accepted.status_code == 201, accepted.text


def test_terminated_supervisor_cannot_accept_a_current_report(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATED-SUPERVISOR",
    ).json()
    # Termination arrives in #30. Seed this otherwise unreachable legacy state
    # structurally, then exercise the #25 rule only through the public HTTP seam.
    with company_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE employee SET status = 'terminated', "
                "termination_date = hire_date WHERE id = :id"
            ),
            {"id": supervisor["id"]},
        )

    rejected = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="REPORT-TO-TERMINATED",
        supervisor_id=supervisor["id"],
    )

    assert rejected.status_code == 409, rejected.text
    assert rejected.json()["detail"]["code"] == "EMPLOYEE_SUPERVISOR_NOT_WORKING"
