from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, BrokenBarrierError, Event, Thread, local

from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import event
from sqlalchemy.engine import Engine

from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)


def test_concurrent_ordinary_edits_have_one_version_winner(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    created = onboard_employee(
        client, normal_user_token_headers, assignment, code="RACE-EMPLOYEE-EDIT"
    ).json()
    employee_url = f"{EMPLOYEES_URL}{created['id']}"
    barrier = Barrier(2)

    def edit(name: str) -> Response:
        barrier.wait()
        return client.patch(
            employee_url,
            headers=normal_user_token_headers,
            json={"name": name, "version": 1},
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(edit, ["并发姓名甲", "并发姓名乙"]))

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    winner = next(response for response in responses if response.status_code == 200)
    assert client.get(employee_url, headers=normal_user_token_headers).json() == (
        winner.json()
    )


def test_ordinary_edit_and_confirmation_share_the_same_version_boundary(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    created = onboard_employee(
        client, normal_user_token_headers, assignment, code="RACE-CONFIRM-EDIT"
    ).json()
    employee_url = f"{EMPLOYEES_URL}{created['id']}"
    barrier = Barrier(2)

    def edit() -> Response:
        barrier.wait()
        return client.patch(
            employee_url,
            headers=normal_user_token_headers,
            json={"name": "编辑与转正竞争", "version": 1},
        )

    def confirm() -> Response:
        barrier.wait()
        return client.post(
            f"{employee_url}/confirm",
            headers=normal_user_token_headers,
            json={"version": 1},
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        edit_future = executor.submit(edit)
        confirm_future = executor.submit(confirm)
        responses = [edit_future.result(), confirm_future.result()]

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    winner = next(response for response in responses if response.status_code == 200)
    assert winner.json()["version"] == 2
    assert client.get(employee_url, headers=normal_user_token_headers).json() == (
        winner.json()
    )


def test_concurrent_reporting_changes_cannot_create_a_cycle(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    first = onboard_employee(
        client, normal_user_token_headers, assignment, code="REPORT-RACE-A"
    ).json()
    second = onboard_employee(
        client, normal_user_token_headers, assignment, code="REPORT-RACE-B"
    ).json()
    barrier = Barrier(2)

    def change_supervisor(
        employee: dict[str, object], supervisor: dict[str, object]
    ) -> Response:
        barrier.wait()
        return client.patch(
            f"{EMPLOYEES_URL}{employee['id']}",
            headers=normal_user_token_headers,
            json={"supervisor_id": supervisor["id"], "version": 1},
        )

    first_lock_rendezvous = Barrier(2)
    thread_state = local()

    def pause_after_each_threads_first_employee_lock(
        _connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        if (
            "FROM employee" not in statement
            or "FOR UPDATE" not in statement
            or getattr(thread_state, "paused", False)
        ):
            return
        thread_state.paused = True
        try:
            # With employee-first locking both threads now hold their own row and
            # proceed into opposing supervisor locks. With a company graph lock,
            # the timeout lets the single serialized writer finish instead.
            first_lock_rendezvous.wait(timeout=1)
        except BrokenBarrierError:
            pass

    event.listen(
        company_engine,
        "after_cursor_execute",
        pause_after_each_threads_first_employee_lock,
    )
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(change_supervisor, first, second),
                executor.submit(change_supervisor, second, first),
            ]
            responses = [future.result() for future in futures]
    finally:
        event.remove(
            company_engine,
            "after_cursor_execute",
            pause_after_each_threads_first_employee_lock,
        )

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "EMPLOYEE_SUPERVISOR_CYCLE"
    listed = client.get(EMPLOYEES_URL, headers=normal_user_token_headers).json()["data"]
    by_id = {employee["id"]: employee for employee in listed}
    first_current = by_id[first["id"]]
    second_current = by_id[second["id"]]
    assert not (
        first_current["supervisor"]
        and first_current["supervisor"]["id"] == second["id"]
        and second_current["supervisor"]
        and second_current["supervisor"]["id"] == first["id"]
    )
    assert sum(employee["supervisor"] is None for employee in listed) == 1


def test_locked_edit_rereads_version_after_a_fresh_command_commits(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    created = onboard_employee(
        client, normal_user_token_headers, assignment, code="LOCK-VERSION-RECHECK"
    ).json()
    employee_url = f"{EMPLOYEES_URL}{created['id']}"
    lock_started = Event()
    release_lock = Event()
    stale_responses: list[Response] = []
    has_paused = False

    def pause_stale_writer_before_company_lock(
        _connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        nonlocal has_paused
        if not has_paused and "FROM company" in statement and "FOR UPDATE" in statement:
            has_paused = True
            lock_started.set()
            assert release_lock.wait(timeout=10)

    def stale_edit() -> None:
        stale_responses.append(
            client.patch(
                employee_url,
                headers=normal_user_token_headers,
                json={"name": "过期写入", "version": 1},
            )
        )

    event.listen(
        company_engine, "before_cursor_execute", pause_stale_writer_before_company_lock
    )
    writer = Thread(target=stale_edit)
    try:
        writer.start()
        assert lock_started.wait(timeout=5)
        fresh = client.patch(
            employee_url,
            headers=normal_user_token_headers,
            json={"name": "已提交新值", "version": 1},
        )
        assert fresh.status_code == 200, fresh.text
        release_lock.set()
        writer.join(timeout=10)
    finally:
        release_lock.set()
        writer.join(timeout=10)
        event.remove(
            company_engine,
            "before_cursor_execute",
            pause_stale_writer_before_company_lock,
        )

    assert not writer.is_alive()
    assert len(stale_responses) == 1
    stale = stale_responses[0]
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    assert client.get(employee_url, headers=normal_user_token_headers).json() == (
        fresh.json()
    )


def test_stale_confirmation_and_edit_never_overwrite_a_newer_version(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    created = onboard_employee(
        client, normal_user_token_headers, assignment, code="SEQUENTIAL-VERSIONS"
    ).json()
    employee_url = f"{EMPLOYEES_URL}{created['id']}"
    edited_response = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={"name": "先保存的新版本", "version": 1},
    )
    assert edited_response.status_code == 200, edited_response.text
    edited = edited_response.json()

    stale_confirmation = client.post(
        f"{employee_url}/confirm",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert stale_confirmation.status_code == 409, stale_confirmation.text
    assert stale_confirmation.json()["detail"]["code"] == ("EMPLOYEE_VERSION_CONFLICT")
    assert client.get(employee_url, headers=normal_user_token_headers).json() == edited

    confirmed_response = client.post(
        f"{employee_url}/confirm",
        headers=normal_user_token_headers,
        json={"version": 2},
    )
    assert confirmed_response.status_code == 200, confirmed_response.text
    confirmed = confirmed_response.json()
    stale_edit = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={"name": "不得覆盖转正", "version": 2},
    )
    assert stale_edit.status_code == 409, stale_edit.text
    assert stale_edit.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    assert client.get(employee_url, headers=normal_user_token_headers).json() == (
        confirmed
    )
