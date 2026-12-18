from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy.engine import Engine

from tests.api.routes.cost_centers.test_cost_center_lock_rechecks import (
    run_after_other_command,
)
from tests.api.routes.employees.test_employee_termination import terminate_employee
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)


def test_termination_and_ordinary_edit_have_one_version_winner(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TERMINATE-RACE-EDIT"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATE-RACE-EDIT-EMPLOYEE",
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    barrier = Barrier(2)

    def edit() -> Response:
        barrier.wait()
        return client.patch(
            employee_url,
            headers=normal_user_token_headers,
            json={"name": "并发普通编辑", "version": employee["version"]},
        )

    def terminate() -> Response:
        barrier.wait()
        return terminate_employee(client, normal_user_token_headers, employee)

    with ThreadPoolExecutor(max_workers=2) as executor:
        edit_future = executor.submit(edit)
        termination_future = executor.submit(terminate)
        responses = [edit_future.result(), termination_future.result()]

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    winner = next(response for response in responses if response.status_code == 200)
    assert winner.json()["version"] == employee["version"] + 1
    assert client.get(employee_url, headers=normal_user_token_headers).json() == (
        winner.json()
    )


def test_termination_rereads_version_after_waiting_for_company_graph_lock(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TERMINATE-LOCK-VERSION"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATE-LOCK-VERSION-EMPLOYEE",
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"

    stale_termination, fresh_edit = run_after_other_command(
        engine=company_engine,
        waiting_command=lambda: terminate_employee(
            client, normal_user_token_headers, employee
        ),
        other_command=lambda: client.patch(
            employee_url,
            headers=normal_user_token_headers,
            json={"name": "等待期间已提交的新版本", "version": employee["version"]},
        ),
    )

    assert fresh_edit.status_code == 200, fresh_edit.text
    assert stale_termination.status_code == 409, stale_termination.text
    assert stale_termination.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    assert client.get(employee_url, headers=normal_user_token_headers).json() == (
        fresh_edit.json()
    )


def test_termination_rechecks_handover_after_waiting_for_company_graph_lock(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TERMINATE-LOCK-HANDOVER"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATE-LOCK-HANDOVER-MANAGER",
    ).json()
    report = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="TERMINATE-LOCK-HANDOVER-REPORT",
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    before = client.get(employee_url, headers=normal_user_token_headers).json()

    termination, handover = run_after_other_command(
        engine=company_engine,
        waiting_command=lambda: terminate_employee(
            client, normal_user_token_headers, employee
        ),
        other_command=lambda: client.patch(
            f"{EMPLOYEES_URL}{report['id']}",
            headers=normal_user_token_headers,
            json={"supervisor_id": employee["id"], "version": report["version"]},
        ),
    )

    assert handover.status_code == 200, handover.text
    assert termination.status_code == 409, termination.text
    assert termination.json()["detail"]["code"] == "EMPLOYEE_HANDOVER_INCOMPLETE"
    assert client.get(employee_url, headers=normal_user_token_headers).json() == before
    current_report = client.get(
        f"{EMPLOYEES_URL}{report['id']}", headers=normal_user_token_headers
    )
    assert current_report.json()["supervisor"]["id"] == employee["id"]
