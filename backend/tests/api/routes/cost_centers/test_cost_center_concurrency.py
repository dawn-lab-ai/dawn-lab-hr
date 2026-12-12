from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event, Thread, local

from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.core.config import settings
from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_company,
    create_cost_center,
)

COMPANIES_URL = f"{settings.API_V1_STR}/administrative/companies/"


def test_concurrent_edits_have_one_winner_and_one_version_conflict(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    cost_center = create_cost_center(
        client, normal_user_token_headers, str(company["id"]), "RACE-EDIT"
    ).json()
    url = f"{COST_CENTERS_URL}{cost_center['id']}"
    barrier = Barrier(2)

    def edit(name: str) -> Response:
        barrier.wait()
        return client.patch(
            url,
            headers=normal_user_token_headers,
            json={"note": None, "name": name, "sort_order": 0, "version": 1},
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(edit, ["研发一部", "研发二部"]))

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == ("COST_CENTER_VERSION_CONFLICT")
    winner = next(response for response in responses if response.status_code == 200)
    assert client.get(url, headers=normal_user_token_headers).json() == winner.json()


def test_locked_command_rereads_version_after_waiting_for_company_graph(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    company = create_company(client, normal_user_token_headers)
    cost_center = create_cost_center(
        client, normal_user_token_headers, str(company["id"]), "LOCK-REFRESH"
    ).json()
    url = f"{COST_CENTERS_URL}{cost_center['id']}"
    company_lock_started = Event()
    release_company_lock = Event()
    stale_response: list[Response] = []
    has_paused_first_lock = False

    def pause_stale_writer_before_company_lock(
        _connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        nonlocal has_paused_first_lock
        if (
            not has_paused_first_lock
            and "FROM company" in statement
            and "FOR UPDATE" in statement
        ):
            has_paused_first_lock = True
            company_lock_started.set()
            assert release_company_lock.wait(timeout=10)

    event.listen(
        company_engine,
        "before_cursor_execute",
        pause_stale_writer_before_company_lock,
    )

    def stale_edit() -> None:
        stale_response.append(
            client.patch(
                url,
                headers=normal_user_token_headers,
                json={"note": None, "name": "过期写入", "sort_order": 0, "version": 1},
            )
        )

    writer = Thread(target=stale_edit)
    try:
        writer.start()
        assert company_lock_started.wait(timeout=5)
        fresh = client.patch(
            url,
            headers=normal_user_token_headers,
            json={"note": None, "name": "已提交新值", "sort_order": 4, "version": 1},
        )
        assert fresh.status_code == 200, fresh.text
        release_company_lock.set()
        writer.join(timeout=10)
    finally:
        release_company_lock.set()
        writer.join(timeout=10)
        event.remove(
            company_engine,
            "before_cursor_execute",
            pause_stale_writer_before_company_lock,
        )

    assert not writer.is_alive()
    assert len(stale_response) == 1
    stale = stale_response[0]
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == ("COST_CENTER_VERSION_CONFLICT")
    current = client.get(url, headers=normal_user_token_headers)
    assert current.json() == fresh.json()


def test_concurrent_code_allocation_has_one_winner_per_company(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    barrier = Barrier(2)

    def allocate(name: str) -> Response:
        barrier.wait()
        response = create_cost_center(
            client,
            normal_user_token_headers,
            company_id,
            "Race-01",
            name=name,
        )
        assert "duplicate key" not in response.text
        return response

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(allocate, ["研发一部", "研发二部"]))

    assert sorted(response.status_code for response in responses) == [201, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "COST_CENTER_CODE_CONFLICT"
    listed = client.get(
        COST_CENTERS_URL,
        headers=normal_user_token_headers,
        params={"company_id": company_id},
    )
    assert listed.json()["count"] == 1


def test_concurrent_code_corrections_have_one_unique_key_winner(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    cost_centers = [
        create_cost_center(client, normal_user_token_headers, company_id, code).json()
        for code in ["CORRECT-A", "CORRECT-B"]
    ]
    barrier = Barrier(2)

    def correct(cost_center: dict[str, object]) -> Response:
        barrier.wait()
        return client.post(
            f"{COST_CENTERS_URL}{cost_center['id']}/code",
            headers=normal_user_token_headers,
            json={"code": "Race-Target", "version": 1},
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(correct, cost_centers))

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "COST_CENTER_CODE_CONFLICT"
    assert "duplicate key" not in loser.text
    current = client.get(
        COST_CENTERS_URL,
        headers=normal_user_token_headers,
        params={"company_id": company_id},
    ).json()["data"]
    assert sum(item["code"] == "Race-Target" for item in current) == 1
    assert sum(item["version"] == 2 for item in current) == 1


def test_concurrent_moves_cannot_create_a_cycle(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    first = create_cost_center(
        client, normal_user_token_headers, company_id, "NODE-A"
    ).json()
    second = create_cost_center(
        client, normal_user_token_headers, company_id, "NODE-B"
    ).json()
    barrier = Barrier(2)

    def move(cost_center: dict[str, object], parent: dict[str, object]) -> Response:
        barrier.wait()
        return client.post(
            f"{COST_CENTERS_URL}{cost_center['id']}/parent",
            headers=normal_user_token_headers,
            json={"parent_id": parent["id"], "version": 1},
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(move, first, second),
            executor.submit(move, second, first),
        ]
        responses = [future.result() for future in futures]

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "COST_CENTER_CYCLE"
    current = client.get(
        COST_CENTERS_URL,
        headers=normal_user_token_headers,
        params={"company_id": company_id},
    ).json()["data"]
    by_id = {item["id"]: item for item in current}
    first_current = by_id[first["id"]]
    second_current = by_id[second["id"]]
    assert not (
        first_current["parent_id"] == second["id"]
        and second_current["parent_id"] == first["id"]
    )
    assert sum(item["parent_id"] is None for item in current) == 1


def test_parent_deactivation_and_move_recheck_after_company_lock(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    parent = create_cost_center(
        client, normal_user_token_headers, company_id, "PARENT"
    ).json()
    cost_center = create_cost_center(
        client, normal_user_token_headers, company_id, "CHILD"
    ).json()
    barrier = Barrier(2)

    def deactivate() -> Response:
        barrier.wait()
        return client.post(
            f"{COST_CENTERS_URL}{parent['id']}/deactivate",
            headers=normal_user_token_headers,
            json={"version": 1},
        )

    def move() -> Response:
        barrier.wait()
        return client.post(
            f"{COST_CENTERS_URL}{cost_center['id']}/parent",
            headers=normal_user_token_headers,
            json={"parent_id": parent["id"], "version": 1},
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        deactivation_future = executor.submit(deactivate)
        move_future = executor.submit(move)
        deactivation = deactivation_future.result()
        movement = move_future.result()

    assert deactivation.status_code == 200, deactivation.text
    if movement.status_code == 200:
        assert movement.json()["parent_id"] == parent["id"]
    else:
        assert movement.status_code == 409, movement.text
        assert movement.json()["detail"]["code"] == ("COST_CENTER_PARENT_INACTIVE")
        assert (
            client.get(
                f"{COST_CENTERS_URL}{cost_center['id']}",
                headers=normal_user_token_headers,
            ).json()["parent_id"]
            is None
        )
    assert (
        client.get(
            f"{COST_CENTERS_URL}{parent['id']}", headers=normal_user_token_headers
        ).json()["is_active"]
        is False
    )


def test_company_deactivation_and_cost_center_creation_are_serialized(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    barrier = Barrier(2)

    def deactivate() -> Response:
        barrier.wait()
        return client.post(
            f"{COMPANIES_URL}{company_id}/deactivate",
            headers=normal_user_token_headers,
            json={"version": 1},
        )

    def create() -> Response:
        barrier.wait()
        return create_cost_center(
            client, normal_user_token_headers, company_id, "RACE-STATUS"
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        deactivation_future = executor.submit(deactivate)
        create_future = executor.submit(create)
        deactivation = deactivation_future.result()
        creation = create_future.result()

    assert deactivation.status_code == 200, deactivation.text
    if creation.status_code != 201:
        assert creation.status_code == 409, creation.text
        assert creation.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_INACTIVE"
    assert (
        client.get(
            f"{COMPANIES_URL}{company_id}", headers=normal_user_token_headers
        ).json()["is_active"]
        is False
    )


def test_parent_delete_and_child_creation_recheck_after_company_lock(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    parent = create_cost_center(
        client, normal_user_token_headers, company_id, "PARENT"
    ).json()
    barrier = Barrier(2)

    def delete() -> Response:
        barrier.wait()
        return client.request(
            "DELETE",
            f"{COST_CENTERS_URL}{parent['id']}",
            headers=normal_user_token_headers,
            json={"version": 1},
        )

    def create_child() -> Response:
        barrier.wait()
        return create_cost_center(
            client,
            normal_user_token_headers,
            company_id,
            "CHILD",
            parent_id=parent["id"],
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        delete_future = executor.submit(delete)
        create_future = executor.submit(create_child)
        deletion = delete_future.result()
        creation = create_future.result()

    if deletion.status_code == 204:
        assert creation.status_code == 404, creation.text
        assert creation.json()["detail"]["code"] == ("COST_CENTER_PARENT_NOT_FOUND")
    else:
        assert deletion.status_code == 409, deletion.text
        assert deletion.json()["detail"]["code"] == ("COST_CENTER_DELETE_PROTECTED")
        assert creation.status_code == 201, creation.text
        current_parent = client.get(
            f"{COST_CENTERS_URL}{parent['id']}", headers=normal_user_token_headers
        )
        assert current_parent.status_code == 200
        current_child = client.get(
            f"{COST_CENTERS_URL}{creation.json()['id']}",
            headers=normal_user_token_headers,
        )
        assert current_child.json()["parent_id"] == parent["id"]


def test_opposite_cross_company_moves_return_mismatch_without_node_lock_deadlock(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    first_company = create_company(client, normal_user_token_headers, "CROSS-A")
    second_company = create_company(client, normal_user_token_headers, "CROSS-B")
    first = create_cost_center(
        client, normal_user_token_headers, str(first_company["id"]), "NODE-A"
    ).json()
    second = create_cost_center(
        client, normal_user_token_headers, str(second_company["id"]), "NODE-B"
    ).json()
    barrier = Barrier(2)
    parent_lock_barrier = Barrier(2)
    thread_state = local()

    def synchronize_parent_locks(
        _connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        if "FROM cost_center" not in statement or "FOR UPDATE" not in statement:
            return
        lock_count = getattr(thread_state, "lock_count", 0) + 1
        thread_state.lock_count = lock_count
        if lock_count == 2:
            parent_lock_barrier.wait(timeout=10)

    event.listen(company_engine, "before_cursor_execute", synchronize_parent_locks)

    def move(cost_center: dict[str, object], parent: dict[str, object]) -> Response:
        barrier.wait()
        return client.post(
            f"{COST_CENTERS_URL}{cost_center['id']}/parent",
            headers=normal_user_token_headers,
            json={"parent_id": parent["id"], "version": 1},
        )

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(
                executor.map(
                    lambda args: move(*args), [(first, second), (second, first)]
                )
            )
    finally:
        event.remove(company_engine, "before_cursor_execute", synchronize_parent_locks)

    for response in responses:
        assert response.status_code == 409, response.text
        assert response.json()["detail"]["code"] == "COST_CENTER_COMPANY_MISMATCH"
    for cost_center in [first, second]:
        current = client.get(
            f"{COST_CENTERS_URL}{cost_center['id']}",
            headers=normal_user_token_headers,
        )
        assert current.json() == cost_center
