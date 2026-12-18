from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy.engine import Engine

from tests.api.routes.cost_centers.test_cost_center_lock_rechecks import (
    run_after_other_command,
)
from tests.api.routes.employees.test_employee_transfer import transfer_employee
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import COMPANIES_URL


def test_transfer_and_ordinary_edit_have_one_version_winner(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-RACE-SOURCE"
    )
    target = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-RACE-TARGET"
    )
    employee = onboard_employee(
        client, normal_user_token_headers, source, code="TRANSFER-RACE-EMPLOYEE"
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

    def transfer() -> Response:
        barrier.wait()
        return transfer_employee(client, normal_user_token_headers, employee, target)

    with ThreadPoolExecutor(max_workers=2) as executor:
        edit_future = executor.submit(edit)
        transfer_future = executor.submit(transfer)
        responses = [edit_future.result(), transfer_future.result()]

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    winner = next(response for response in responses if response.status_code == 200)
    assert winner.json()["version"] == employee["version"] + 1
    assert client.get(employee_url, headers=normal_user_token_headers).json() == (
        winner.json()
    )


def test_transfer_rereads_version_after_waiting_for_company_graph_lock(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-LOCK-SOURCE"
    )
    target = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-LOCK-TARGET"
    )
    employee = onboard_employee(
        client, normal_user_token_headers, source, code="TRANSFER-LOCK-EMPLOYEE"
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"

    stale_transfer, fresh_edit = run_after_other_command(
        engine=company_engine,
        waiting_command=lambda: transfer_employee(
            client, normal_user_token_headers, employee, target
        ),
        other_command=lambda: client.patch(
            employee_url,
            headers=normal_user_token_headers,
            json={"name": "等待期间已提交的新版本", "version": employee["version"]},
        ),
    )

    assert fresh_edit.status_code == 200, fresh_edit.text
    assert stale_transfer.status_code == 409, stale_transfer.text
    assert stale_transfer.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    assert client.get(employee_url, headers=normal_user_token_headers).json() == (
        fresh_edit.json()
    )


def test_transfer_rechecks_target_company_after_waiting_for_graph_lock(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-DEACTIVATE-SOURCE"
    )
    target = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-DEACTIVATE-TARGET"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        source,
        code="TRANSFER-DEACTIVATE-EMPLOYEE",
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    before = client.get(employee_url, headers=normal_user_token_headers).json()

    transfer, deactivation = run_after_other_command(
        engine=company_engine,
        waiting_command=lambda: transfer_employee(
            client, normal_user_token_headers, employee, target
        ),
        other_command=lambda: client.post(
            f"{COMPANIES_URL}{target[0]['id']}/deactivate",
            headers=normal_user_token_headers,
            json={"version": target[0]["version"]},
        ),
    )

    assert deactivation.status_code == 200, deactivation.text
    assert transfer.status_code == 409, transfer.text
    assert transfer.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_INACTIVE"
    assert client.get(employee_url, headers=normal_user_token_headers).json() == before


def test_transfer_rechecks_handover_after_waiting_for_graph_lock(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-HANDOVER-LOCK-SOURCE"
    )
    target = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-HANDOVER-LOCK-TARGET"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        source,
        code="TRANSFER-HANDOVER-LOCK-MANAGER",
    ).json()
    report = onboard_employee(
        client,
        normal_user_token_headers,
        source,
        code="TRANSFER-HANDOVER-LOCK-REPORT",
        supervisor_id=employee["id"],
    ).json()

    transfer, handover = run_after_other_command(
        engine=company_engine,
        waiting_command=lambda: transfer_employee(
            client, normal_user_token_headers, employee, target
        ),
        other_command=lambda: client.patch(
            f"{EMPLOYEES_URL}{report['id']}",
            headers=normal_user_token_headers,
            json={"supervisor_id": None, "version": report["version"]},
        ),
    )

    assert handover.status_code == 200, handover.text
    assert transfer.status_code == 200, transfer.text
    assert transfer.json()["company"] == target[0]
    current_report = client.get(
        f"{EMPLOYEES_URL}{report['id']}", headers=normal_user_token_headers
    )
    assert current_report.json()["supervisor"] is None
