import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from tests.api.routes.departments.test_departments import (
    DEPARTMENTS_URL,
    create_department,
)
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)


def test_assign_replace_and_clear_department_manager_across_departments(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, department, _ = assignment
    other_department = create_department(
        client,
        normal_user_token_headers,
        str(company["id"]),
        "MANAGER-OTHER-DEPT",
    ).json()
    probationary = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MANAGER-PROBATION",
        name="同名负责人",
        department_id=other_department["id"],
        status="probation",
    ).json()
    active = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MANAGER-ACTIVE",
        name="同名负责人",
        status="active",
    ).json()
    department_url = f"{DEPARTMENTS_URL}{department['id']}"
    manager_url = f"{department_url}/manager"

    assigned_response = client.post(
        manager_url,
        headers=normal_user_token_headers,
        json={"manager_id": probationary["id"], "version": 1},
    )

    assert assigned_response.status_code == 200, assigned_response.text
    assigned = assigned_response.json()
    assert assigned["manager_id"] == probationary["id"]
    assert assigned["manager"] == {
        "id": probationary["id"],
        "code": "MANAGER-PROBATION",
        "name": "同名负责人",
        "status": "probation",
    }
    assert assigned["version"] == 2
    current_probationary = client.get(
        f"{EMPLOYEES_URL}{probationary['id']}", headers=normal_user_token_headers
    ).json()
    assert current_probationary["department"]["id"] == other_department["id"]
    assert current_probationary["position"]["id"] == probationary["position"]["id"]
    assert current_probationary["cost_center"] is None

    replaced_response = client.post(
        manager_url,
        headers=normal_user_token_headers,
        json={"manager_id": active["id"], "version": 2},
    )
    assert replaced_response.status_code == 200, replaced_response.text
    replaced = replaced_response.json()
    assert replaced["manager_id"] == active["id"]
    assert replaced["manager"]["code"] == "MANAGER-ACTIVE"
    assert replaced["manager"]["status"] == "active"
    assert replaced["version"] == 3

    cleared_response = client.post(
        manager_url,
        headers=normal_user_token_headers,
        json={"manager_id": None, "version": 3},
    )
    assert cleared_response.status_code == 200, cleared_response.text
    cleared = cleared_response.json()
    assert cleared["manager_id"] is None
    assert cleared["manager"] is None
    assert cleared["version"] == 4
    assert (
        client.get(department_url, headers=normal_user_token_headers).json() == cleared
    )
    listed = client.get(
        DEPARTMENTS_URL,
        headers=normal_user_token_headers,
        params={"company_id": company["id"]},
    ).json()
    assert listed["count"] == 2
    assert {item["id"]: item["manager"] for item in listed["data"]} == {
        department["id"]: None,
        other_department["id"]: None,
    }


def test_department_manager_rejects_missing_foreign_and_terminated_employees(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    _, department, _ = assignment
    foreign_assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="MANAGER-FOREIGN"
    )
    foreign = onboard_employee(
        client,
        normal_user_token_headers,
        foreign_assignment,
        code="MANAGER-FOREIGN-EMP",
        status="active",
    ).json()
    terminated = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MANAGER-TERMINATED",
        status="active",
    ).json()
    # Termination has no public command yet. Match the existing supervisor tests
    # by seeding only this state; every manager behavior below uses public HTTP.
    with company_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE employee SET status = 'terminated', "
                "termination_date = hire_date WHERE id = :id"
            ),
            {"id": terminated["id"]},
        )
    department_url = f"{DEPARTMENTS_URL}{department['id']}"
    before = client.get(department_url, headers=normal_user_token_headers).json()

    for manager_id, error_code in [
        (uuid.uuid7(), "EMPLOYEE_RESPONSIBILITY_NOT_FOUND"),
        (foreign["id"], "EMPLOYEE_RESPONSIBILITY_COMPANY_MISMATCH"),
        (terminated["id"], "EMPLOYEE_RESPONSIBILITY_NOT_WORKING"),
    ]:
        response = client.post(
            f"{department_url}/manager",
            headers=normal_user_token_headers,
            json={"manager_id": str(manager_id), "version": 1},
        )
        assert response.status_code == (
            404 if error_code == "EMPLOYEE_RESPONSIBILITY_NOT_FOUND" else 409
        ), response.text
        assert response.json()["detail"]["code"] == error_code
        assert client.get(department_url, headers=normal_user_token_headers).json() == (
            before
        )
