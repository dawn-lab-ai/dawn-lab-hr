from collections.abc import Callable
from threading import Event, Thread

from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import event
from sqlalchemy.engine import Engine

from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_company,
    create_cost_center,
)


def run_after_other_command(
    *,
    engine: Engine,
    waiting_command: Callable[[], Response],
    other_command: Callable[[], Response],
) -> tuple[Response, Response]:
    """Hold one command before its graph lock until another command commits."""
    lock_started = Event()
    release_lock = Event()
    waiting_responses: list[Response] = []
    other_responses: list[Response] = []
    has_paused = False

    def pause_before_company_lock(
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

    def run_waiting_command() -> None:
        waiting_responses.append(waiting_command())

    def run_other_command() -> None:
        other_responses.append(other_command())

    event.listen(engine, "before_cursor_execute", pause_before_company_lock)
    writer = Thread(target=run_waiting_command)
    other = Thread(target=run_other_command)
    try:
        writer.start()
        assert lock_started.wait(timeout=5)
        other.start()
        other.join(timeout=10)
    finally:
        release_lock.set()
        writer.join(timeout=10)
        other.join(timeout=10)
        event.remove(engine, "before_cursor_execute", pause_before_company_lock)

    assert not writer.is_alive()
    assert not other.is_alive()
    assert len(waiting_responses) == 1
    assert len(other_responses) == 1
    return waiting_responses[0], other_responses[0]


def make_parent_and_child(
    client: TestClient, headers: dict[str, str]
) -> tuple[dict[str, object], dict[str, object]]:
    company = create_company(client, headers)
    company_id = str(company["id"])
    parent = create_cost_center(client, headers, company_id, "PARENT").json()
    child = create_cost_center(client, headers, company_id, "CHILD").json()
    return parent, child


def test_delete_rechecks_direct_children_after_move_commits(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    parent, child = make_parent_and_child(client, normal_user_token_headers)
    deletion, movement = run_after_other_command(
        engine=company_engine,
        waiting_command=lambda: client.request(
            "DELETE",
            f"{COST_CENTERS_URL}{parent['id']}",
            headers=normal_user_token_headers,
            json={"version": 1},
        ),
        other_command=lambda: client.post(
            f"{COST_CENTERS_URL}{child['id']}/parent",
            headers=normal_user_token_headers,
            json={"parent_id": parent["id"], "version": 1},
        ),
    )

    assert movement.status_code == 200, movement.text
    assert deletion.status_code == 409, deletion.text
    assert deletion.json()["detail"]["code"] == "COST_CENTER_DELETE_PROTECTED"
    current = client.get(
        f"{COST_CENTERS_URL}{child['id']}", headers=normal_user_token_headers
    )
    assert current.json()["parent_id"] == parent["id"]


def test_move_rechecks_parent_existence_after_delete_commits(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    parent, child = make_parent_and_child(client, normal_user_token_headers)
    movement, deletion = run_after_other_command(
        engine=company_engine,
        waiting_command=lambda: client.post(
            f"{COST_CENTERS_URL}{child['id']}/parent",
            headers=normal_user_token_headers,
            json={"parent_id": parent["id"], "version": 1},
        ),
        other_command=lambda: client.request(
            "DELETE",
            f"{COST_CENTERS_URL}{parent['id']}",
            headers=normal_user_token_headers,
            json={"version": 1},
        ),
    )

    assert deletion.status_code == 204, deletion.text
    assert movement.status_code == 404, movement.text
    assert movement.json()["detail"]["code"] == "COST_CENTER_PARENT_NOT_FOUND"
    current = client.get(
        f"{COST_CENTERS_URL}{child['id']}", headers=normal_user_token_headers
    )
    assert current.json()["parent_id"] is None


def test_move_rechecks_parent_availability_after_deactivation_commits(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    parent, child = make_parent_and_child(client, normal_user_token_headers)
    movement, deactivation = run_after_other_command(
        engine=company_engine,
        waiting_command=lambda: client.post(
            f"{COST_CENTERS_URL}{child['id']}/parent",
            headers=normal_user_token_headers,
            json={"parent_id": parent["id"], "version": 1},
        ),
        other_command=lambda: client.post(
            f"{COST_CENTERS_URL}{parent['id']}/deactivate",
            headers=normal_user_token_headers,
            json={"version": 1},
        ),
    )

    assert deactivation.status_code == 200, deactivation.text
    assert movement.status_code == 409, movement.text
    assert movement.json()["detail"]["code"] == "COST_CENTER_PARENT_INACTIVE"
    current = client.get(
        f"{COST_CENTERS_URL}{child['id']}", headers=normal_user_token_headers
    )
    assert current.json()["parent_id"] is None
