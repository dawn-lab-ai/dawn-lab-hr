from fastapi.testclient import TestClient

from tests.api.routes.cost_centers.test_cost_centers import create_cost_center
from tests.api.routes.departments.test_departments import create_department
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import create_company, create_position


def test_ordinary_edit_updates_profile_and_preserves_omitted_values(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    created = onboard_employee(client, normal_user_token_headers, assignment).json()
    employee_url = f"{EMPLOYEES_URL}{created['id']}"

    edited_response = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={"name": "林岚（已改名）", "gender": "female", "version": 1},
    )

    assert edited_response.status_code == 200, edited_response.text
    edited = edited_response.json()
    assert edited == {
        **created,
        "name": "林岚（已改名）",
        "gender": "female",
        "version": 2,
    }
    assert client.get(employee_url, headers=normal_user_token_headers).json() == edited

    cleared_response = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={"gender": None, "version": 2},
    )
    assert cleared_response.status_code == 200, cleared_response.text
    assert cleared_response.json() == {**edited, "gender": None, "version": 3}


def test_department_position_supervisor_and_cost_are_independently_editable(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, original_department, original_position = assignment
    company_id = str(company["id"])
    new_department = create_department(
        client, normal_user_token_headers, company_id, "DEPT-NEW"
    ).json()
    new_position = create_position(
        client, normal_user_token_headers, company_id, "POS-NEW"
    ).json()
    original_supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="SUPERVISOR-ORIGINAL",
        status="active",
    ).json()
    probation_supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="SUPERVISOR-PROBATION-EDIT",
        status="probation",
    ).json()
    cost_company = create_company(client, normal_user_token_headers, "EDIT-COST")
    cost_company_id = str(cost_company["id"])
    original_cost = create_cost_center(
        client, normal_user_token_headers, cost_company_id, "EDIT-COST-ROOT"
    ).json()
    new_cost = create_cost_center(
        client,
        normal_user_token_headers,
        cost_company_id,
        "EDIT-COST-CHILD",
        parent_id=original_cost["id"],
    ).json()
    created = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="INDEPENDENT-EDIT",
        supervisor_id=original_supervisor["id"],
        cost_center_id=original_cost["id"],
    ).json()
    employee_url = f"{EMPLOYEES_URL}{created['id']}"

    department_response = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={"department_id": new_department["id"], "version": 1},
    )
    assert department_response.status_code == 200, department_response.text
    department_edited = department_response.json()
    assert department_edited["department"] == new_department
    assert department_edited["position"] == original_position
    assert department_edited["supervisor"]["id"] == original_supervisor["id"]
    assert department_edited["cost_center"]["id"] == original_cost["id"]
    assert department_edited["version"] == 2

    position_response = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={"position_id": new_position["id"], "version": 2},
    )
    assert position_response.status_code == 200, position_response.text
    position_edited = position_response.json()
    assert position_edited["department"] == new_department
    assert position_edited["position"] == new_position
    assert position_edited["supervisor"]["id"] == original_supervisor["id"]
    assert position_edited["cost_center"]["id"] == original_cost["id"]

    supervisor_response = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={"supervisor_id": probation_supervisor["id"], "version": 3},
    )
    assert supervisor_response.status_code == 200, supervisor_response.text
    supervisor_edited = supervisor_response.json()
    assert supervisor_edited["company"]["id"] == company_id
    assert supervisor_edited["department"] == new_department
    assert supervisor_edited["position"] == new_position
    assert supervisor_edited["supervisor"]["status"] == "probation"
    assert supervisor_edited["supervisor"]["id"] == probation_supervisor["id"]
    assert supervisor_edited["cost_center"]["id"] == original_cost["id"]

    cost_response = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={"cost_center_id": new_cost["id"], "version": 4},
    )
    assert cost_response.status_code == 200, cost_response.text
    cost_edited = cost_response.json()
    assert cost_edited["company"]["id"] == company_id
    assert cost_edited["department"] == new_department
    assert cost_edited["position"] == new_position
    assert cost_edited["supervisor"]["id"] == probation_supervisor["id"]
    assert cost_edited["cost_center"]["id"] == new_cost["id"]
    assert cost_edited["cost_center"]["company_id"] == cost_company_id
    assert [node["id"] for node in cost_edited["cost_center"]["path"]] == [
        original_cost["id"],
        new_cost["id"],
    ]

    cost_cleared_response = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={"cost_center_id": None, "version": 5},
    )
    assert cost_cleared_response.status_code == 200, cost_cleared_response.text
    cost_cleared = cost_cleared_response.json()
    assert cost_cleared["cost_center"] is None
    assert cost_cleared["supervisor"]["id"] == probation_supervisor["id"]
    assert cost_cleared["department"] == new_department
    assert cost_cleared["position"] == new_position

    supervisor_cleared_response = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={"supervisor_id": None, "version": 6},
    )
    assert supervisor_cleared_response.status_code == 200, (
        supervisor_cleared_response.text
    )
    cleared = supervisor_cleared_response.json()
    assert cleared["supervisor"] is None
    assert cleared["cost_center"] is None
    assert cleared["department"] == new_department
    assert cleared["position"] == new_position
    assert client.get(employee_url, headers=normal_user_token_headers).json() == cleared


def test_confirmation_only_moves_probation_to_active_and_preserves_assignments(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, _, _ = assignment
    supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CONFIRM-SUPERVISOR",
        status="probation",
    ).json()
    cost_center = create_cost_center(
        client, normal_user_token_headers, str(company["id"]), "CONFIRM-COST"
    ).json()
    created = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CONFIRM-EMPLOYEE",
        supervisor_id=supervisor["id"],
        cost_center_id=cost_center["id"],
    ).json()
    employee_url = f"{EMPLOYEES_URL}{created['id']}"

    confirmed_response = client.post(
        f"{employee_url}/confirm",
        headers=normal_user_token_headers,
        json={"version": created["version"]},
    )

    assert confirmed_response.status_code == 200, confirmed_response.text
    confirmed = confirmed_response.json()
    assert confirmed == {
        **created,
        "status": "active",
        "version": created["version"] + 1,
    }
    assert confirmed["hire_date"] == created["hire_date"]
    assert confirmed["company"] == created["company"]
    assert confirmed["department"] == created["department"]
    assert confirmed["position"] == created["position"]
    assert confirmed["supervisor"] == created["supervisor"]
    assert confirmed["cost_center"] == created["cost_center"]
    assert (
        client.get(employee_url, headers=normal_user_token_headers).json() == confirmed
    )

    repeated = client.post(
        f"{employee_url}/confirm",
        headers=normal_user_token_headers,
        json={"version": confirmed["version"]},
    )
    assert repeated.status_code == 409, repeated.text
    assert repeated.json()["detail"]["code"] == "EMPLOYEE_NOT_PROBATION"
    assert (
        client.get(employee_url, headers=normal_user_token_headers).json() == confirmed
    )
