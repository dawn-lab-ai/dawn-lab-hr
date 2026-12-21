from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient
from httpx import Response

from tests.api.routes.employees.test_employee_code_correction import (
    correct_employee_code,
)
from tests.api.routes.employees.test_employee_date_correction import (
    correct_employee_dates,
)
from tests.api.routes.employees.test_employee_snapshot_correction import (
    build_terminated_snapshot,
    correct_employee_snapshot,
)
from tests.api.routes.employees.test_employee_termination import terminate_employee
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)


def test_code_correction_and_ordinary_edit_have_one_version_winner(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="CORR-RACE-CODE"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CORR-RACE-CODE-EMPLOYEE",
    ).json()
    barrier = Barrier(2)

    def edit() -> Response:
        barrier.wait()
        return client.patch(
            f"{EMPLOYEES_URL}{employee['id']}",
            headers=normal_user_token_headers,
            json={"name": "并发普通编辑", "version": employee["version"]},
        )

    def code_correction() -> Response:
        barrier.wait()
        return correct_employee_code(
            client, normal_user_token_headers, employee, "CORR-RACE-CODE-NEW"
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        edit_future = executor.submit(edit)
        code_future = executor.submit(code_correction)
        responses = [edit_future.result(), code_future.result()]

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    winner = next(response for response in responses if response.status_code == 200)
    assert winner.json()["version"] == employee["version"] + 1
    assert (
        client.get(
            f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
        ).json()
        == winner.json()
    )


def test_date_correction_and_termination_have_one_version_winner(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="CORR-RACE-DATE"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CORR-RACE-DATE-EMPLOYEE",
        hire_date="2026-01-01",
    ).json()
    barrier = Barrier(2)

    def date_correction() -> Response:
        barrier.wait()
        return correct_employee_dates(
            client, normal_user_token_headers, employee, hire_date="2026-01-05"
        )

    def termination() -> Response:
        barrier.wait()
        return terminate_employee(client, normal_user_token_headers, employee)

    with ThreadPoolExecutor(max_workers=2) as executor:
        date_future = executor.submit(date_correction)
        termination_future = executor.submit(termination)
        responses = [date_future.result(), termination_future.result()]

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    winner = next(response for response in responses if response.status_code == 200)
    assert winner.json()["version"] == employee["version"] + 1


def test_snapshot_correction_and_edit_have_one_version_winner(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    snapshot = build_terminated_snapshot(
        client, normal_user_token_headers, company_code="CORR-RACE-SNAP"
    )
    replacement = onboard_employee(
        client,
        normal_user_token_headers,
        create_administrative_assignment(
            client, normal_user_token_headers, company_code="CORR-RACE-SNAP-OTHER"
        ),
        code="CORR-RACE-SNAP-OTHER-EMPLOYEE",
    ).json()
    barrier = Barrier(2)

    def edit() -> Response:
        barrier.wait()
        return correct_employee_code(
            client,
            normal_user_token_headers,
            snapshot,
            "CORR-RACE-SNAP-EMPLOYEE-RENAMED",
        )

    def snapshot_correction() -> Response:
        barrier.wait()
        return correct_employee_snapshot(
            client, normal_user_token_headers, snapshot, supervisor_id=replacement["id"]
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        edit_future = executor.submit(edit)
        snapshot_future = executor.submit(snapshot_correction)
        responses = [edit_future.result(), snapshot_future.result()]

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    winner = next(response for response in responses if response.status_code == 200)
    assert winner.json()["version"] == snapshot["version"] + 1
    assert (
        client.get(
            f"{EMPLOYEES_URL}{snapshot['id']}", headers=normal_user_token_headers
        ).json()
        == winner.json()
    )


def test_mutual_snapshot_corrections_complete_without_deadlock(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    first = build_terminated_snapshot(
        client, normal_user_token_headers, company_code="CORR-SNAP-DEADLOCK-A"
    )
    second = build_terminated_snapshot(
        client, normal_user_token_headers, company_code="CORR-SNAP-DEADLOCK-B"
    )
    barrier = Barrier(2)

    def correct_first() -> Response:
        barrier.wait()
        return correct_employee_snapshot(
            client, normal_user_token_headers, first, supervisor_id=second["id"]
        )

    def correct_second() -> Response:
        barrier.wait()
        return correct_employee_snapshot(
            client, normal_user_token_headers, second, supervisor_id=first["id"]
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        first_future = executor.submit(correct_first)
        second_future = executor.submit(correct_second)
        responses = [first_future.result(), second_future.result()]

    assert sorted(response.status_code for response in responses) == [200, 200]
    assert (
        client.get(
            f"{EMPLOYEES_URL}{first['id']}", headers=normal_user_token_headers
        ).json()["supervisor"]["id"]
        == second["id"]
    )
    assert (
        client.get(
            f"{EMPLOYEES_URL}{second['id']}", headers=normal_user_token_headers
        ).json()["supervisor"]["id"]
        == first["id"]
    )
