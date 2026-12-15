from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_cost_center,
)
from tests.api.routes.departments.test_departments import (
    DEPARTMENTS_URL,
    create_department,
)
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import create_position


def test_employee_changes_and_owner_lifecycle_preserve_responsibility_relations(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, department, _ = assignment
    company_id = str(company["id"])
    cost_center = create_cost_center(
        client, normal_user_token_headers, company_id, "RESPONSIBILITY-COST"
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="RESPONSIBILITY-EMPLOYEE",
        status="probation",
    ).json()
    department_url = f"{DEPARTMENTS_URL}{department['id']}"
    cost_center_url = f"{COST_CENTERS_URL}{cost_center['id']}"

    for url in [f"{department_url}/manager", f"{cost_center_url}/manager"]:
        response = client.post(
            url,
            headers=normal_user_token_headers,
            json={"manager_id": employee["id"], "version": 1},
        )
        assert response.status_code == 200, response.text
        assert response.json()["manager"]["status"] == "probation"

    new_department = create_department(
        client, normal_user_token_headers, company_id, "RESPONSIBILITY-NEW-DEPT"
    ).json()
    new_position = create_position(
        client, normal_user_token_headers, company_id, "RESPONSIBILITY-NEW-POS"
    ).json()
    new_cost = create_cost_center(
        client, normal_user_token_headers, company_id, "RESPONSIBILITY-NEW-COST"
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    edited_employee_response = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={
            "name": "负责人当前姓名",
            "department_id": new_department["id"],
            "position_id": new_position["id"],
            "cost_center_id": new_cost["id"],
            "version": 1,
        },
    )
    assert edited_employee_response.status_code == 200, edited_employee_response.text
    confirmed_response = client.post(
        f"{employee_url}/confirm",
        headers=normal_user_token_headers,
        json={"version": 2},
    )
    assert confirmed_response.status_code == 200, confirmed_response.text

    for url in [department_url, cost_center_url]:
        current = client.get(url, headers=normal_user_token_headers).json()
        assert current["manager_id"] == employee["id"]
        assert current["manager"]["name"] == "负责人当前姓名"
        assert current["manager"]["status"] == "active"

    department_edit = client.patch(
        department_url,
        headers=normal_user_token_headers,
        json={"name": "保留负责人的部门", "sort_order": 3, "version": 2},
    )
    assert department_edit.status_code == 200, department_edit.text
    assert department_edit.json()["manager_id"] == employee["id"]
    cost_edit = client.patch(
        cost_center_url,
        headers=normal_user_token_headers,
        json={
            "name": "保留负责人的成本中心",
            "note": "普通资料编辑",
            "sort_order": 3,
            "version": 2,
        },
    )
    assert cost_edit.status_code == 200, cost_edit.text
    assert cost_edit.json()["manager_id"] == employee["id"]

    department_inactive = client.post(
        f"{department_url}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 3},
    )
    assert department_inactive.status_code == 200, department_inactive.text
    assert department_inactive.json()["manager_id"] == employee["id"]
    cost_inactive = client.post(
        f"{cost_center_url}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 3},
    )
    assert cost_inactive.status_code == 200, cost_inactive.text
    assert cost_inactive.json()["manager_id"] == employee["id"]

    inactive_edit = client.patch(
        department_url,
        headers=normal_user_token_headers,
        json={"name": "停用后仍保留负责人", "sort_order": 4, "version": 4},
    )
    assert inactive_edit.status_code == 200, inactive_edit.text
    assert inactive_edit.json()["manager_id"] == employee["id"]
    inactive_cost_edit = client.patch(
        cost_center_url,
        headers=normal_user_token_headers,
        json={
            "name": "停用后仍保留负责人",
            "note": None,
            "sort_order": 4,
            "version": 4,
        },
    )
    assert inactive_cost_edit.status_code == 200, inactive_cost_edit.text
    assert inactive_cost_edit.json()["manager_id"] == employee["id"]

    current_employee = client.get(
        employee_url, headers=normal_user_token_headers
    ).json()
    assert current_employee["department"]["id"] == new_department["id"]
    assert current_employee["position"]["id"] == new_position["id"]
    assert current_employee["cost_center"]["id"] == new_cost["id"]
    assert current_employee["status"] == "active"

    for field in ["manager", "manager_id"]:
        rejected = client.patch(
            department_url,
            headers=normal_user_token_headers,
            json={
                "name": "不得普通编辑负责人",
                "sort_order": 4,
                "version": 5,
                field: None,
            },
        )
        assert rejected.status_code == 422, rejected.text
        assert (
            client.get(department_url, headers=normal_user_token_headers).json()[
                "manager_id"
            ]
            == employee["id"]
        )


def test_terminated_existing_manager_stays_visible_and_can_be_handed_over(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, department, _ = assignment
    cost_center = create_cost_center(
        client,
        normal_user_token_headers,
        str(company["id"]),
        "TERMINATED-EXISTING-COST",
    ).json()
    terminated = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATED-EXISTING-MANAGER",
        status="active",
    ).json()
    replacement = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="ACTIVE-REPLACEMENT-MANAGER",
        status="active",
    ).json()
    department_url = f"{DEPARTMENTS_URL}{department['id']}"
    cost_center_url = f"{COST_CENTERS_URL}{cost_center['id']}"
    for url in [f"{department_url}/manager", f"{cost_center_url}/manager"]:
        response = client.post(
            url,
            headers=normal_user_token_headers,
            json={"manager_id": terminated["id"], "version": 1},
        )
        assert response.status_code == 200, response.text

    # Termination has no public command yet. Seed only this state, then verify
    # existing-reference reads and explicit handover through public HTTP.
    with company_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE employee SET status = 'terminated', "
                "termination_date = hire_date WHERE id = :id"
            ),
            {"id": terminated["id"]},
        )

    for url in [department_url, cost_center_url]:
        current = client.get(url, headers=normal_user_token_headers).json()
        assert current["manager_id"] == terminated["id"]
        assert current["manager"]["status"] == "terminated"

    unchanged = client.post(
        f"{department_url}/manager",
        headers=normal_user_token_headers,
        json={"manager_id": terminated["id"], "version": 2},
    )
    assert unchanged.status_code == 409, unchanged.text
    assert unchanged.json()["detail"]["code"] == ("EMPLOYEE_RESPONSIBILITY_NOT_WORKING")
    cleared = client.post(
        f"{department_url}/manager",
        headers=normal_user_token_headers,
        json={"manager_id": None, "version": 2},
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["manager"] is None

    replaced = client.post(
        f"{cost_center_url}/manager",
        headers=normal_user_token_headers,
        json={"manager_id": replacement["id"], "version": 2},
    )
    assert replaced.status_code == 200, replaced.text
    assert replaced.json()["manager_id"] == replacement["id"]
    assert replaced.json()["manager"]["status"] == "active"
