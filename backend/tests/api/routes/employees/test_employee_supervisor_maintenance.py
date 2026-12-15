import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from tests.api.routes.departments.test_departments import create_department
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import create_position


def test_new_supervisor_can_cross_departments_but_cannot_create_a_cycle(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, _, _ = assignment
    other_department = create_department(
        client, normal_user_token_headers, str(company["id"]), "SUPERVISOR-DEPT"
    ).json()
    other_position = create_position(
        client, normal_user_token_headers, str(company["id"]), "SUPERVISOR-POS"
    ).json()
    root = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="REPORT-ROOT",
        department_id=other_department["id"],
        position_id=other_position["id"],
    ).json()
    middle = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="REPORT-MIDDLE",
        supervisor_id=root["id"],
    ).json()
    leaf = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="REPORT-LEAF",
        supervisor_id=middle["id"],
    ).json()
    root_url = f"{EMPLOYEES_URL}{root['id']}"

    cross_department = client.patch(
        f"{EMPLOYEES_URL}{leaf['id']}",
        headers=normal_user_token_headers,
        json={"supervisor_id": root["id"], "version": 1},
    )
    assert cross_department.status_code == 200, cross_department.text
    assert cross_department.json()["supervisor"]["id"] == root["id"]
    assert cross_department.json()["department"]["id"] != other_department["id"]
    assert cross_department.json()["position"]["id"] != other_position["id"]

    for supervisor_id in [root["id"], leaf["id"]]:
        cycle = client.patch(
            root_url,
            headers=normal_user_token_headers,
            json={"supervisor_id": supervisor_id, "version": 1},
        )
        assert cycle.status_code == 409, cycle.text
        assert cycle.json()["detail"]["code"] == "EMPLOYEE_SUPERVISOR_CYCLE"
        assert client.get(root_url, headers=normal_user_token_headers).json() == root


def test_missing_foreign_and_terminated_supervisors_are_rejected_without_changes(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    created = onboard_employee(
        client, normal_user_token_headers, assignment, code="REPORT-VALIDATION"
    ).json()
    foreign_assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="FOREIGN-REPORT"
    )
    foreign = onboard_employee(
        client,
        normal_user_token_headers,
        foreign_assignment,
        code="FOREIGN-REPORT-SUPERVISOR",
    ).json()
    terminated = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATED-REPORT-SUPERVISOR",
    ).json()
    # Termination is delivered by a later issue. Seed only this unreachable state;
    # exercise the edit rule entirely through the public API.
    with company_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE employee SET status = 'terminated', "
                "termination_date = hire_date WHERE id = :id"
            ),
            {"id": terminated["id"]},
        )
    employee_url = f"{EMPLOYEES_URL}{created['id']}"

    for supervisor_id, status_code, error_code in [
        (foreign["id"], 409, "EMPLOYEE_SUPERVISOR_COMPANY_MISMATCH"),
        (str(uuid.uuid7()), 404, "EMPLOYEE_SUPERVISOR_NOT_FOUND"),
        (terminated["id"], 409, "EMPLOYEE_SUPERVISOR_NOT_WORKING"),
    ]:
        rejected = client.patch(
            employee_url,
            headers=normal_user_token_headers,
            json={"name": "不应保存", "supervisor_id": supervisor_id, "version": 1},
        )
        assert rejected.status_code == status_code, rejected.text
        assert rejected.json()["detail"]["code"] == error_code
        assert client.get(employee_url, headers=normal_user_token_headers).json() == (
            created
        )
