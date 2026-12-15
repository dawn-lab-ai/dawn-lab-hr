import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.core.config import settings
from tests.api.routes.cost_centers.test_cost_centers import create_cost_center
from tests.api.routes.departments.test_departments import create_department
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import create_company, create_position


def test_ordinary_edit_forbids_company_status_and_other_shortcuts(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    created = onboard_employee(client, normal_user_token_headers, assignment).json()
    employee_url = f"{EMPLOYEES_URL}{created['id']}"

    for field, value in [
        ("company_id", str(uuid.uuid7())),
        ("status", "active"),
        ("code", "CHANGED-CODE"),
        ("hire_date", "2025-01-01"),
        ("termination_date", "2026-01-02"),
        ("id", str(uuid.uuid7())),
        ("unexpected", True),
    ]:
        response = client.patch(
            employee_url,
            headers=normal_user_token_headers,
            json={"name": "不应保存", "version": 1, field: value},
        )
        assert response.status_code == 422, (field, response.text)
        assert (
            client.get(employee_url, headers=normal_user_token_headers).json()
            == created
        )

    for field in ["name", "department_id", "position_id"]:
        response = client.patch(
            employee_url,
            headers=normal_user_token_headers,
            json={field: None, "version": 1},
        )
        assert response.status_code == 422, (field, response.text)


def test_unchanged_inactive_references_remain_visible_and_can_be_resubmitted(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, department, position = assignment
    cost_center = create_cost_center(
        client, normal_user_token_headers, str(company["id"]), "EXISTING-COST"
    ).json()
    created = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        cost_center_id=cost_center["id"],
    ).json()
    employee_url = f"{EMPLOYEES_URL}{created['id']}"

    department_inactive = client.post(
        f"{settings.API_V1_STR}/administrative/departments/"
        f"{department['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": department["version"]},
    )
    assert department_inactive.status_code == 200, department_inactive.text
    position_inactive = client.post(
        f"{settings.API_V1_STR}/positions/{position['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": position["version"]},
    )
    assert position_inactive.status_code == 200, position_inactive.text
    cost_inactive = client.post(
        f"{settings.API_V1_STR}/cost-centers/{cost_center['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": cost_center["version"]},
    )
    assert cost_inactive.status_code == 200, cost_inactive.text
    company_inactive = client.post(
        f"{settings.API_V1_STR}/administrative/companies/{company['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": company["version"]},
    )
    assert company_inactive.status_code == 200, company_inactive.text

    before = client.get(employee_url, headers=normal_user_token_headers).json()
    assert before["company"]["is_active"] is False
    assert before["department"]["is_active"] is False
    assert before["position"]["is_active"] is False
    assert before["cost_center"]["is_active"] is False

    edited_response = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={
            "name": "保留既有停用引用",
            "department_id": department["id"],
            "position_id": position["id"],
            "cost_center_id": cost_center["id"],
            "version": 1,
        },
    )

    assert edited_response.status_code == 200, edited_response.text
    assert edited_response.json() == {
        **before,
        "name": "保留既有停用引用",
        "version": 2,
    }


def test_new_relationship_targets_must_be_same_company_and_available(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, _, _ = assignment
    company_id = str(company["id"])
    inactive_department = create_department(
        client, normal_user_token_headers, company_id, "INACTIVE-DEPT-EDIT"
    ).json()
    inactive_position = create_position(
        client, normal_user_token_headers, company_id, "INACTIVE-POS-EDIT"
    ).json()
    available_department = create_department(
        client, normal_user_token_headers, company_id, "AVAILABLE-BEFORE-COMPANY-OFF"
    ).json()
    cost_company = create_company(client, normal_user_token_headers, "UPDATE-COST")
    cost_company_id = str(cost_company["id"])
    inactive_cost = create_cost_center(
        client, normal_user_token_headers, cost_company_id, "INACTIVE-COST-EDIT"
    ).json()
    active_cost = create_cost_center(
        client, normal_user_token_headers, cost_company_id, "ACTIVE-COST-COMPANY-OFF"
    ).json()
    created = onboard_employee(
        client, normal_user_token_headers, assignment, code="VALIDATE-EDIT"
    ).json()
    employee_url = f"{EMPLOYEES_URL}{created['id']}"

    for url in [
        f"{settings.API_V1_STR}/administrative/departments/"
        f"{inactive_department['id']}/deactivate",
        f"{settings.API_V1_STR}/positions/{inactive_position['id']}/deactivate",
        f"{settings.API_V1_STR}/cost-centers/{inactive_cost['id']}/deactivate",
    ]:
        deactivated = client.post(
            url, headers=normal_user_token_headers, json={"version": 1}
        )
        assert deactivated.status_code == 200, deactivated.text

    for field, target_id, error_code in [
        (
            "department_id",
            inactive_department["id"],
            "EMPLOYEE_DEPARTMENT_INACTIVE",
        ),
        ("position_id", inactive_position["id"], "EMPLOYEE_POSITION_INACTIVE"),
        ("cost_center_id", inactive_cost["id"], "EMPLOYEE_COST_CENTER_INACTIVE"),
    ]:
        rejected = client.patch(
            employee_url,
            headers=normal_user_token_headers,
            json={"name": "不应部分保存", field: target_id, "version": 1},
        )
        assert rejected.status_code == 409, (field, rejected.text)
        assert rejected.json()["detail"]["code"] == error_code
        assert (
            client.get(employee_url, headers=normal_user_token_headers).json()
            == created
        )

    other_assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="FOREIGN-EDIT"
    )
    _, foreign_department, foreign_position = other_assignment
    for field, target_id in [
        ("department_id", foreign_department["id"]),
        ("position_id", foreign_position["id"]),
    ]:
        mismatch = client.patch(
            employee_url,
            headers=normal_user_token_headers,
            json={field: target_id, "version": 1},
        )
        assert mismatch.status_code == 409, mismatch.text
        assert mismatch.json()["detail"]["code"] == (
            "EMPLOYEE_ADMINISTRATIVE_COMPANY_MISMATCH"
        )

    cost_company_inactive = client.post(
        f"{settings.API_V1_STR}/administrative/companies/"
        f"{cost_company['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": cost_company["version"]},
    )
    assert cost_company_inactive.status_code == 200, cost_company_inactive.text
    inactive_cost_company = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={"cost_center_id": active_cost["id"], "version": 1},
    )
    assert inactive_cost_company.status_code == 409, inactive_cost_company.text
    assert inactive_cost_company.json()["detail"]["code"] == (
        "ADMIN_ORG_COMPANY_INACTIVE"
    )

    administrative_company_inactive = client.post(
        f"{settings.API_V1_STR}/administrative/companies/{company['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": company["version"]},
    )
    assert administrative_company_inactive.status_code == 200, (
        administrative_company_inactive.text
    )
    before = client.get(employee_url, headers=normal_user_token_headers).json()
    inactive_administrative_company = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={"department_id": available_department["id"], "version": 1},
    )
    assert inactive_administrative_company.status_code == 409, (
        inactive_administrative_company.text
    )
    assert inactive_administrative_company.json()["detail"]["code"] == (
        "ADMIN_ORG_COMPANY_INACTIVE"
    )
    assert client.get(employee_url, headers=normal_user_token_headers).json() == before


def test_terminated_snapshot_relationships_require_a_dedicated_correction_command(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, _, _ = assignment
    company_id = str(company["id"])
    new_department = create_department(
        client, normal_user_token_headers, company_id, "TERMINATED-NEW-DEPT"
    ).json()
    new_position = create_position(
        client, normal_user_token_headers, company_id, "TERMINATED-NEW-POS"
    ).json()
    supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATED-EDIT-SUPERVISOR",
    ).json()
    cost_center = create_cost_center(
        client, normal_user_token_headers, company_id, "TERMINATED-NEW-COST"
    ).json()
    created = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATED-ORDINARY-EDIT",
    ).json()
    with company_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE employee SET status = 'terminated', "
                "termination_date = hire_date WHERE id = :id"
            ),
            {"id": created["id"]},
        )
    employee_url = f"{EMPLOYEES_URL}{created['id']}"
    before = client.get(employee_url, headers=normal_user_token_headers).json()
    assert before["status"] == "terminated"

    for changes in [
        {"department_id": new_department["id"]},
        {"position_id": new_position["id"]},
        {"supervisor_id": supervisor["id"]},
        {"cost_center_id": cost_center["id"]},
    ]:
        rejected = client.patch(
            employee_url,
            headers=normal_user_token_headers,
            json={**changes, "name": "不得随关系部分保存", "version": 1},
        )
        assert rejected.status_code == 409, rejected.text
        assert rejected.json()["detail"]["code"] == "EMPLOYEE_NOT_WORKING"
        assert client.get(employee_url, headers=normal_user_token_headers).json() == (
            before
        )

    profile = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={"name": "仅纠正普通资料", "gender": "female", "version": 1},
    )
    assert profile.status_code == 200, profile.text
    assert profile.json() == {
        **before,
        "name": "仅纠正普通资料",
        "gender": "female",
        "version": 2,
    }
