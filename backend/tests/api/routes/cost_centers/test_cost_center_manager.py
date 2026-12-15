from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_cost_center,
)
from tests.api.routes.departments.test_departments import create_department
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import create_company


def test_assign_replace_and_clear_cost_center_manager_without_assignment_restrictions(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, _, _ = assignment
    other_department = create_department(
        client,
        normal_user_token_headers,
        str(company["id"]),
        "COST-MANAGER-OTHER-DEPT",
    ).json()
    independent_cost_company = create_company(
        client, normal_user_token_headers, "COST-MANAGER-INDEPENDENT"
    )
    employee_cost = create_cost_center(
        client,
        normal_user_token_headers,
        str(independent_cost_company["id"]),
        "EMPLOYEE-INDEPENDENT-COST",
    ).json()
    cost_center = create_cost_center(
        client,
        normal_user_token_headers,
        str(company["id"]),
        "COST-WITH-MANAGER",
    ).json()
    probationary = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="COST-MANAGER-PROBATION",
        department_id=other_department["id"],
        cost_center_id=employee_cost["id"],
        status="probation",
    ).json()
    active = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="COST-MANAGER-ACTIVE",
        status="active",
    ).json()
    cost_center_url = f"{COST_CENTERS_URL}{cost_center['id']}"
    manager_url = f"{cost_center_url}/manager"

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
        "code": "COST-MANAGER-PROBATION",
        "name": "林岚",
        "status": "probation",
    }
    current_employee = client.get(
        f"{EMPLOYEES_URL}{probationary['id']}", headers=normal_user_token_headers
    ).json()
    assert current_employee["department"]["id"] == other_department["id"]
    assert current_employee["cost_center"]["id"] == employee_cost["id"]
    assert current_employee["company"]["id"] == company["id"]

    replaced_response = client.post(
        manager_url,
        headers=normal_user_token_headers,
        json={"manager_id": active["id"], "version": 2},
    )
    assert replaced_response.status_code == 200, replaced_response.text
    assert replaced_response.json()["manager"]["id"] == active["id"]
    assert replaced_response.json()["version"] == 3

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
    assert client.get(cost_center_url, headers=normal_user_token_headers).json() == (
        cleared
    )


def test_cost_center_manager_rejects_foreign_and_terminated_employees(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, _, _ = assignment
    cost_center = create_cost_center(
        client,
        normal_user_token_headers,
        str(company["id"]),
        "INELIGIBLE-COST-MANAGER",
    ).json()
    foreign_assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="FOREIGN-COST-MANAGER"
    )
    foreign = onboard_employee(
        client,
        normal_user_token_headers,
        foreign_assignment,
        code="FOREIGN-COST-MANAGER-EMP",
    ).json()
    terminated = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATED-COST-MANAGER",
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
    owner_url = f"{COST_CENTERS_URL}{cost_center['id']}"
    before = client.get(owner_url, headers=normal_user_token_headers).json()

    for manager_id, error_code in [
        (foreign["id"], "EMPLOYEE_RESPONSIBILITY_COMPANY_MISMATCH"),
        (terminated["id"], "EMPLOYEE_RESPONSIBILITY_NOT_WORKING"),
    ]:
        response = client.post(
            f"{owner_url}/manager",
            headers=normal_user_token_headers,
            json={"manager_id": manager_id, "version": 1},
        )
        assert response.status_code == 409, response.text
        assert response.json()["detail"]["code"] == error_code
        assert client.get(owner_url, headers=normal_user_token_headers).json() == before
