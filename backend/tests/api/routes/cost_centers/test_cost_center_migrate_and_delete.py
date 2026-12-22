"""Migrate-and-delete orchestration for a cost center.

The cost-center application service owns one transaction: recheck direct
children and any termination snapshot reference, migrate every working
current cost reference through the employee public contract, then delete the
source center. Cross-module orchestration shares the caller's transaction,
and any mid-way failure keeps the source center and every original
reference.
"""

import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from tests.api.routes.cost_centers.test_cost_center_lock_rechecks import (
    run_after_other_command,
)
from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_cost_center,
)
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)


def _terminate(
    client: TestClient, headers: dict[str, str], employee: dict[str, object]
) -> None:
    terminated = client.post(
        f"{EMPLOYEES_URL}{employee['id']}/terminate",
        headers=headers,
        json={
            "termination_date": datetime.now(UTC).date().isoformat(),
            "version": employee["version"],
        },
    )
    assert terminated.status_code == 200, terminated.text


def _migrate_and_delete(
    client: TestClient,
    headers: dict[str, str],
    cost_center: dict[str, object],
    target_cost_center_id: str | None,
) -> object:
    return client.post(
        f"{COST_CENTERS_URL}{cost_center['id']}/migrate-and-delete",
        headers=headers,
        json={
            "target_cost_center_id": target_cost_center_id,
            "version": cost_center["version"],
        },
    )


def test_migrate_and_delete_moves_every_working_reference_then_deletes(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    home_assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="MDEL-HOME"
    )
    source = create_cost_center(
        client,
        normal_user_token_headers,
        str(home_assignment[0]["id"]),
        "MDEL-SRC",
    ).json()
    target = create_cost_center(
        client,
        normal_user_token_headers,
        str(home_assignment[0]["id"]),
        "MDEL-DST",
    ).json()
    same_company = onboard_employee(
        client,
        normal_user_token_headers,
        home_assignment,
        code="MDEL-SAME",
        cost_center_id=str(source["id"]),
    ).json()
    foreign_assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="MDEL-FOREIGN"
    )
    cross_company = onboard_employee(
        client,
        normal_user_token_headers,
        foreign_assignment,
        code="MDEL-CROSS",
        cost_center_id=str(source["id"]),
    ).json()

    response = _migrate_and_delete(
        client, normal_user_token_headers, source, str(target["id"])
    )

    assert response.status_code == 204, response.text
    assert (
        client.get(
            f"{COST_CENTERS_URL}{source['id']}", headers=normal_user_token_headers
        ).status_code
        == 404
    )
    for employee in (same_company, cross_company):
        current = client.get(
            f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
        ).json()
        assert current["cost_center"]["id"] == target["id"]
        assert current["cost_center"]["company_id"] == home_assignment[0]["id"]
        assert current["version"] == employee["version"] + 1
    # The business code stays permanently reserved after the deletion.
    reused = create_cost_center(
        client, normal_user_token_headers, str(home_assignment[0]["id"]), "mdel-src"
    )
    assert reused.status_code == 409, reused.text
    assert reused.json()["detail"]["code"] == "COST_CENTER_CODE_CONFLICT"


def test_migrate_and_delete_supports_unassigned_target(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="MDEL-UNASSIGNED"
    )
    source = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-UNASSIGNED-SRC",
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MDEL-UNASSIGNED-EMP",
        cost_center_id=str(source["id"]),
    ).json()

    response = _migrate_and_delete(client, normal_user_token_headers, source, None)

    assert response.status_code == 204, response.text
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    ).json()
    assert current["cost_center"] is None
    assert current["version"] == employee["version"] + 1


def test_migrate_and_delete_is_blocked_by_any_snapshot_reference(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="MDEL-SNAPSHOT"
    )
    source = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-SNAPSHOT-SRC",
    ).json()
    target = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-SNAPSHOT-DST",
    ).json()
    working = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MDEL-SNAPSHOT-WORK",
        cost_center_id=str(source["id"]),
    ).json()
    frozen = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MDEL-SNAPSHOT-GONE",
        cost_center_id=str(source["id"]),
    ).json()
    _terminate(client, normal_user_token_headers, frozen)

    response = _migrate_and_delete(
        client, normal_user_token_headers, source, str(target["id"])
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "COST_CENTER_DELETE_PROTECTED"
    assert (
        client.get(
            f"{COST_CENTERS_URL}{source['id']}", headers=normal_user_token_headers
        ).json()
        == source
    )
    current = client.get(
        f"{EMPLOYEES_URL}{working['id']}", headers=normal_user_token_headers
    ).json()
    assert current["cost_center"]["id"] == source["id"]
    assert current["version"] == working["version"]


def test_migrate_and_delete_is_blocked_by_a_direct_child(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="MDEL-CHILD"
    )
    parent = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-CHILD-PARENT",
    ).json()
    child = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-CHILD-LEAF",
        parent_id=str(parent["id"]),
    ).json()
    assert child["parent_id"] == parent["id"]

    response = _migrate_and_delete(client, normal_user_token_headers, parent, None)

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "COST_CENTER_DELETE_PROTECTED"
    assert (
        client.get(
            f"{COST_CENTERS_URL}{parent['id']}", headers=normal_user_token_headers
        ).json()
        == parent
    )


def test_migrate_and_delete_rejects_invalid_and_inactive_targets(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="MDEL-TARGET"
    )
    source = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-TARGET-SRC",
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MDEL-TARGET-EMP",
        cost_center_id=str(source["id"]),
    ).json()

    self_target = _migrate_and_delete(
        client, normal_user_token_headers, source, str(source["id"])
    )
    assert self_target.status_code == 409, self_target.text
    assert (
        self_target.json()["detail"]["code"] == "COST_CENTER_MIGRATION_TARGET_INVALID"
    )

    inactive = create_cost_center(
        client, normal_user_token_headers, str(assignment[0]["id"]), "MDEL-TARGET-OFF"
    ).json()
    deactivated = client.post(
        f"{COST_CENTERS_URL}{inactive['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": inactive["version"]},
    )
    assert deactivated.status_code == 200, deactivated.text
    inactive_response = _migrate_and_delete(
        client, normal_user_token_headers, source, str(inactive["id"])
    )
    assert inactive_response.status_code == 409, inactive_response.text
    assert (
        inactive_response.json()["detail"]["code"]
        == "COST_CENTER_MIGRATION_TARGET_INACTIVE"
    )

    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    ).json()
    assert current["cost_center"]["id"] == source["id"]
    assert current["version"] == employee["version"]


def test_migrate_and_delete_rejects_a_stale_version(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="MDEL-VERSION"
    )
    source = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-VERSION-SRC",
    ).json()
    target = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-VERSION-DST",
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MDEL-VERSION-EMP",
        cost_center_id=str(source["id"]),
    ).json()
    renamed = client.patch(
        f"{COST_CENTERS_URL}{source['id']}",
        headers=normal_user_token_headers,
        json={
            "name": "并发改名",
            "sort_order": source["sort_order"],
            "note": None,
            "version": source["version"],
        },
    )
    assert renamed.status_code == 200, renamed.text

    response = _migrate_and_delete(
        client, normal_user_token_headers, source, str(target["id"])
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "COST_CENTER_VERSION_CONFLICT"
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    ).json()
    assert current["cost_center"]["id"] == source["id"]
    assert current["version"] == employee["version"]


def test_migrate_and_delete_rolls_back_a_midway_delete_failure(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="MDEL-ROLLBACK"
    )
    source = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-ROLLBACK-SRC",
    ).json()
    target = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-ROLLBACK-DST",
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MDEL-ROLLBACK-EMP",
        cost_center_id=str(source["id"]),
    ).json()
    with company_engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE cost_center_mdel_reference_test ("
                "cost_center_id UUID NOT NULL REFERENCES cost_center(id) "
                "ON DELETE RESTRICT)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO cost_center_mdel_reference_test (cost_center_id) "
                "VALUES (:id)"
            ),
            {"id": source["id"]},
        )

    response = _migrate_and_delete(
        client, normal_user_token_headers, source, str(target["id"])
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "COST_CENTER_DELETE_PROTECTED"
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    ).json()
    assert current["cost_center"]["id"] == source["id"]
    assert current["version"] == employee["version"]
    assert (
        client.get(
            f"{COST_CENTERS_URL}{source['id']}", headers=normal_user_token_headers
        ).status_code
        == 200
    )
    with company_engine.begin() as connection:
        connection.execute(text("DROP TABLE cost_center_mdel_reference_test"))


def test_migrate_and_delete_includes_references_committed_while_waiting(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="MDEL-RACE-IN"
    )
    source = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-RACE-IN-SRC",
    ).json()
    target = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-RACE-IN-DST",
    ).json()
    newcomer = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MDEL-RACE-IN-EMP",
    ).json()

    deletion, assignment_response = run_after_other_command(
        engine=company_engine,
        waiting_command=lambda: _migrate_and_delete(
            client, normal_user_token_headers, source, str(target["id"])
        ),
        other_command=lambda: client.patch(
            f"{EMPLOYEES_URL}{newcomer['id']}",
            headers=normal_user_token_headers,
            json={
                "cost_center_id": str(source["id"]),
                "version": newcomer["version"],
            },
        ),
    )

    assert assignment_response.status_code == 200, assignment_response.text
    assert deletion.status_code == 204, deletion.text
    current = client.get(
        f"{EMPLOYEES_URL}{newcomer['id']}", headers=normal_user_token_headers
    ).json()
    assert current["cost_center"]["id"] == target["id"]


def test_assignment_loses_to_a_parallel_migrate_and_delete(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="MDEL-RACE-OUT"
    )
    source = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-RACE-OUT-SRC",
    ).json()
    target = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-RACE-OUT-DST",
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MDEL-RACE-OUT-EMP",
    ).json()

    assignment_response, deletion = run_after_other_command(
        engine=company_engine,
        waiting_command=lambda: client.patch(
            f"{EMPLOYEES_URL}{employee['id']}",
            headers=normal_user_token_headers,
            json={
                "cost_center_id": str(source["id"]),
                "version": employee["version"],
            },
        ),
        other_command=lambda: _migrate_and_delete(
            client, normal_user_token_headers, source, str(target["id"])
        ),
    )

    assert deletion.status_code == 204, deletion.text
    assert assignment_response.status_code == 404, assignment_response.text
    assert assignment_response.json()["detail"]["code"] == "COST_CENTER_NOT_FOUND"
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    ).json()
    assert current["cost_center"] is None


def test_migrate_and_delete_rechecks_the_version_after_the_graph_lock(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="MDEL-RACE-VERSION"
    )
    source = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-RACE-VERSION-SRC",
    ).json()
    target = create_cost_center(
        client,
        normal_user_token_headers,
        str(assignment[0]["id"]),
        "MDEL-RACE-VERSION-DST",
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MDEL-RACE-VERSION-EMP",
        cost_center_id=str(source["id"]),
    ).json()

    deletion, rename = run_after_other_command(
        engine=company_engine,
        waiting_command=lambda: _migrate_and_delete(
            client, normal_user_token_headers, source, str(target["id"])
        ),
        other_command=lambda: client.patch(
            f"{COST_CENTERS_URL}{source['id']}",
            headers=normal_user_token_headers,
            json={
                "name": "等待期间已提交",
                "sort_order": source["sort_order"],
                "note": None,
                "version": source["version"],
            },
        ),
    )

    assert rename.status_code == 200, rename.text
    assert deletion.status_code == 409, deletion.text
    assert deletion.json()["detail"]["code"] == "COST_CENTER_VERSION_CONFLICT"
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    ).json()
    assert current["cost_center"]["id"] == source["id"]


def test_migrate_and_delete_requires_an_existing_center(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    missing_id = uuid.uuid7()
    response = client.post(
        f"{COST_CENTERS_URL}{missing_id}/migrate-and-delete",
        headers=normal_user_token_headers,
        json={"target_cost_center_id": None, "version": 1},
    )
    assert response.status_code == 404, response.text
    assert response.json()["detail"]["code"] == "COST_CENTER_NOT_FOUND"


def test_migrate_and_delete_requires_authentication(client: TestClient) -> None:
    response = client.post(
        f"{COST_CENTERS_URL}{uuid.uuid7()}/migrate-and-delete",
        json={"target_cost_center_id": None, "version": 1},
    )
    assert response.status_code == 401, response.text
