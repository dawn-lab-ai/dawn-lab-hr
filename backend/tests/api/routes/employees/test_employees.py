import uuid

from fastapi.testclient import TestClient
from httpx import Response

from app.core.config import settings
from tests.api.routes.departments.test_departments import create_department
from tests.api.routes.positions.test_positions import create_company, create_position

EMPLOYEES_URL = f"{settings.API_V1_STR}/employees/"


def create_administrative_assignment(
    client: TestClient,
    headers: dict[str, str],
    *,
    company_code: str = "YC-EMP",
) -> tuple[dict[str, object], dict[str, object], dict[str, object]]:
    company = create_company(client, headers, company_code)
    company_id = str(company["id"])
    department = create_department(client, headers, company_id, "DEPT-EMP").json()
    position = create_position(client, headers, company_id, "POS-EMP").json()
    return company, department, position


def onboard_employee(
    client: TestClient,
    headers: dict[str, str],
    assignment: tuple[dict[str, object], dict[str, object], dict[str, object]],
    **overrides: object,
) -> Response:
    company, department, position = assignment
    payload: dict[str, object] = {
        "code": "EMP-001",
        "name": "林岚",
        "gender": None,
        "status": "probation",
        "hire_date": "2026-01-01",
        "company_id": str(company["id"]),
        "department_id": str(department["id"]),
        "position_id": str(position["id"]),
        "supervisor_id": None,
        "cost_center_id": None,
    }
    payload.update(overrides)
    return client.post(EMPLOYEES_URL, headers=headers, json=payload)


def test_onboard_probation_employee_without_optional_relations(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, department, position = assignment

    response = onboard_employee(client, normal_user_token_headers, assignment)

    assert response.status_code == 201, response.text
    created = response.json()
    assert uuid.UUID(created["id"]).version == 7
    assert created == {
        "id": created["id"],
        "code": "EMP-001",
        "name": "林岚",
        "gender": None,
        "status": "probation",
        "hire_date": "2026-01-01",
        "termination_date": None,
        "company": company,
        "department": department,
        "position": position,
        "supervisor": None,
        "cost_center": None,
        "version": 1,
    }


def test_list_and_detail_read_current_view_by_internal_identity(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    created = onboard_employee(client, normal_user_token_headers, assignment).json()

    detail = client.get(
        f"{EMPLOYEES_URL}{created['id']}", headers=normal_user_token_headers
    )
    listed = client.get(EMPLOYEES_URL, headers=normal_user_token_headers)

    assert detail.status_code == 200, detail.text
    assert detail.json() == created
    assert listed.status_code == 200, listed.text
    assert listed.json() == {"data": [created], "count": 1}


def test_active_onboarding_normalizes_code_and_forbids_account_or_date_shortcuts(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)

    created_response = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="\u2003Cafe\u0301  Employee\u00a0",
        status="active",
        gender="male",
    )

    assert created_response.status_code == 201, created_response.text
    created = created_response.json()
    assert created["code"] == "Café  Employee"
    assert created["status"] == "active"
    assert created["gender"] == "male"

    duplicate = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CAFÉ  EMPLOYEE",
        status="active",
    )
    assert duplicate.status_code == 409, duplicate.text
    assert duplicate.json()["detail"]["code"] == "EMPLOYEE_CODE_CONFLICT"
    assert "duplicate key" not in duplicate.text

    for field, value in [
        ("id", str(uuid.uuid7())),
        ("code_key", "another-key"),
        ("termination_date", "2026-01-02"),
        ("user_id", str(uuid.uuid7())),
        ("version", 1),
        ("unexpected", True),
    ]:
        rejected = onboard_employee(
            client,
            normal_user_token_headers,
            assignment,
            code=f"VALID-{field}",
            **{field: value},
        )
        assert rejected.status_code == 422, (field, rejected.text)

    for status in ["pending", "terminated", "transferring"]:
        rejected = onboard_employee(
            client,
            normal_user_token_headers,
            assignment,
            code=f"INVALID-{status}",
            status=status,
        )
        assert rejected.status_code == 422, (status, rejected.text)

    assert client.get(EMPLOYEES_URL, headers=normal_user_token_headers).json()[
        "count"
    ] == 1


def test_same_name_employees_use_natural_order_and_group_wide_code_uniqueness(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    first_assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="ORDER-A"
    )
    second_assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="ORDER-B"
    )
    for assignment, code in [
        (first_assignment, "EMP-2"),
        (first_assignment, "EMP-10"),
        (second_assignment, "EMP-1"),
    ]:
        response = onboard_employee(
            client,
            normal_user_token_headers,
            assignment,
            code=code,
            name="同名员工",
        )
        assert response.status_code == 201, response.text

    listed = client.get(EMPLOYEES_URL, headers=normal_user_token_headers)
    assert listed.status_code == 200, listed.text
    assert listed.json()["count"] == 3
    assert [employee["code"] for employee in listed.json()["data"]] == [
        "EMP-1",
        "EMP-2",
        "EMP-10",
    ]
    assert {employee["name"] for employee in listed.json()["data"]} == {
        "同名员工"
    }
    assert len({employee["id"] for employee in listed.json()["data"]}) == 3

    duplicate = onboard_employee(
        client,
        normal_user_token_headers,
        first_assignment,
        code="emp-1",
    )
    assert duplicate.status_code == 409, duplicate.text
    assert duplicate.json()["detail"]["code"] == "EMPLOYEE_CODE_CONFLICT"


def test_missing_employee_has_stable_not_found_error(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    response = client.get(
        f"{EMPLOYEES_URL}{uuid.uuid7()}", headers=normal_user_token_headers
    )

    assert response.status_code == 404, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_NOT_FOUND"
