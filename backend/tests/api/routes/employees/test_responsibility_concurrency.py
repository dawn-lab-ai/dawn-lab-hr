from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event, Thread

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import event, text
from sqlalchemy.engine import Engine

from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_cost_center,
)
from tests.api.routes.departments.test_departments import DEPARTMENTS_URL
from tests.api.routes.employees.test_employees import (
    create_administrative_assignment,
    onboard_employee,
)


@pytest.mark.parametrize(
    ("resource", "conflict_code"),
    [
        ("department", "ADMIN_ORG_DEPARTMENT_VERSION_CONFLICT"),
        ("cost-center", "COST_CENTER_VERSION_CONFLICT"),
    ],
)
def test_concurrent_manager_changes_have_one_winner_and_one_version_conflict(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    resource: str,
    conflict_code: str,
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, department, _ = assignment
    if resource == "department":
        owner_url = f"{DEPARTMENTS_URL}{department['id']}"
    else:
        cost_center = create_cost_center(
            client,
            normal_user_token_headers,
            str(company["id"]),
            "CONCURRENT-COST-MANAGER",
        ).json()
        owner_url = f"{COST_CENTERS_URL}{cost_center['id']}"
    employees = [
        onboard_employee(
            client,
            normal_user_token_headers,
            assignment,
            code=f"CONCURRENT-{resource}-{suffix}",
            status="active",
        ).json()
        for suffix in ["A", "B"]
    ]
    manager_url = f"{owner_url}/manager"
    barrier = Barrier(2)

    def assign(employee: dict[str, object]) -> Response:
        barrier.wait()
        return client.post(
            manager_url,
            headers=normal_user_token_headers,
            json={"manager_id": employee["id"], "version": 1},
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(assign, employees))

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == conflict_code
    winner = next(response for response in responses if response.status_code == 200)
    assert winner.json()["version"] == 2
    assert (
        client.get(owner_url, headers=normal_user_token_headers).json() == winner.json()
    )


@pytest.mark.parametrize("resource", ["department", "cost-center"])
def test_manager_assignment_rechecks_employee_eligibility_after_lock_wait(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
    resource: str,
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    company, department, _ = assignment
    if resource == "department":
        owner_url = f"{DEPARTMENTS_URL}{department['id']}"
    else:
        cost_center = create_cost_center(
            client,
            normal_user_token_headers,
            str(company["id"]),
            "RACE-ELIGIBILITY-COST",
        ).json()
        owner_url = f"{COST_CENTERS_URL}{cost_center['id']}"
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code=f"RACE-ELIGIBILITY-{resource}",
        status="active",
    ).json()
    lock_started = Event()
    release_employee_lock = Event()
    response: list[Response] = []
    has_paused = False

    def pause_before_employee_lock(
        _connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        nonlocal has_paused
        if (
            not has_paused
            and "FROM employee" in statement
            and "FOR UPDATE" in statement
        ):
            has_paused = True
            lock_started.set()
            assert release_employee_lock.wait(timeout=10)

    event.listen(company_engine, "before_cursor_execute", pause_before_employee_lock)

    def assign() -> None:
        response.append(
            client.post(
                f"{owner_url}/manager",
                headers=normal_user_token_headers,
                json={"manager_id": employee["id"], "version": 1},
            )
        )

    writer = Thread(target=assign)
    try:
        writer.start()
        assert lock_started.wait(timeout=5)
        # No public termination command exists yet. This independent write only
        # creates the lifecycle race; the manager command remains the test seam.
        with company_engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE employee SET status = 'terminated', "
                    "termination_date = hire_date WHERE id = :id"
                ),
                {"id": employee["id"]},
            )
        release_employee_lock.set()
        writer.join(timeout=10)
    finally:
        release_employee_lock.set()
        writer.join(timeout=10)
        event.remove(
            company_engine, "before_cursor_execute", pause_before_employee_lock
        )

    assert not writer.is_alive()
    assert len(response) == 1
    assert response[0].status_code == 409, response[0].text
    assert response[0].json()["detail"]["code"] == (
        "EMPLOYEE_RESPONSIBILITY_NOT_WORKING"
    )
    current = client.get(owner_url, headers=normal_user_token_headers).json()
    assert current["manager_id"] is None
    assert current["version"] == 1
