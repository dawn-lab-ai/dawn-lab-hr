"""Batch cost migration for explicitly selected working employees.

The batch moves only the selected working employees' current cost
attribution in one all-or-nothing transaction: administrative assignments,
status, supervisor and manager relationships, termination snapshots, and
every non-selected employee stay untouched, and no attribution history is
built. Any conflict returns a stable translated code with every original
value preserved.
"""

from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from tests.api.routes.companies.test_companies import COMPANIES_URL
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

BATCH_COST_URL = f"{EMPLOYEES_URL}batch-cost-assignment"


def _batch_payload(
    employees: list[dict[str, object]], cost_center_id: str | None
) -> dict[str, object]:
    return {
        "employees": [
            {"employee_id": employee["id"], "version": employee["version"]}
            for employee in employees
        ],
        "cost_center_id": cost_center_id,
    }


def _migrate_batch(
    client: TestClient,
    headers: dict[str, str],
    employees: list[dict[str, object]],
    cost_center_id: str | None,
) -> object:
    return client.post(
        BATCH_COST_URL, headers=headers, json=_batch_payload(employees, cost_center_id)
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


def _read_employee(
    client: TestClient, headers: dict[str, str], employee: dict[str, object]
) -> dict[str, object]:
    return client.get(f"{EMPLOYEES_URL}{employee['id']}", headers=headers).json()


def test_batch_migration_moves_only_selected_working_employees(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="BATCH-SELECT"
    )
    company_id = str(assignment[0]["id"])
    source = create_cost_center(
        client, normal_user_token_headers, company_id, "BATCH-SRC"
    ).json()
    target = create_cost_center(
        client, normal_user_token_headers, company_id, "BATCH-DST"
    ).json()
    selected = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-SELECT-A",
        cost_center_id=source["id"],
    ).json()
    selected_second = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-SELECT-B",
        cost_center_id=source["id"],
    ).json()
    bystander = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-SELECT-C",
        cost_center_id=source["id"],
    ).json()

    response = _migrate_batch(
        client,
        normal_user_token_headers,
        [selected, selected_second],
        str(target["id"]),
    )

    assert response.status_code == 200, response.text
    migrated = response.json()
    assert migrated["count"] == 2
    assert {item["id"] for item in migrated["data"]} == {
        selected["id"],
        selected_second["id"],
    }
    for item in migrated["data"]:
        assert item["cost_center"]["id"] == target["id"]
        assert item["cost_center"]["path"][-1]["id"] == target["id"]
        assert item["version"] == selected["version"] + 1
    untouched = _read_employee(client, normal_user_token_headers, bystander)
    assert untouched["cost_center"]["id"] == source["id"]
    assert untouched["version"] == bystander["version"]


def test_batch_migration_supports_cross_company_and_unassigned_targets(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="BATCH-HOME"
    )
    foreign_company = client.post(
        COMPANIES_URL,
        headers=normal_user_token_headers,
        json={"code": "BATCH-FOREIGN", "name": "远川贸易"},
    ).json()
    foreign_center = create_cost_center(
        client,
        normal_user_token_headers,
        str(foreign_company["id"]),
        "BATCH-FOREIGN-CC",
    ).json()
    cross = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-CROSS",
    ).json()
    unassigned = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-UNASSIGNED",
    ).json()

    cross_response = _migrate_batch(
        client, normal_user_token_headers, [cross], str(foreign_center["id"])
    )
    assert cross_response.status_code == 200, cross_response.text
    moved = cross_response.json()["data"][0]
    assert moved["company"]["id"] == assignment[0]["id"]
    assert moved["cost_center"]["company_id"] == foreign_company["id"]
    assert moved["cost_center"]["id"] == foreign_center["id"]

    unassigned_response = _migrate_batch(
        client, normal_user_token_headers, [unassigned], None
    )
    assert unassigned_response.status_code == 200, unassigned_response.text
    assert unassigned_response.json()["data"][0]["cost_center"] is None


def test_batch_migration_changes_only_the_current_cost_attribution(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="BATCH-PRESERVE"
    )
    company, department, position = assignment
    source = create_cost_center(
        client, normal_user_token_headers, str(company["id"]), "BATCH-PRESERVE-SRC"
    ).json()
    target = create_cost_center(
        client, normal_user_token_headers, str(company["id"]), "BATCH-PRESERVE-DST"
    ).json()
    supervisor = onboard_employee(
        client, normal_user_token_headers, assignment, code="BATCH-PRESERVE-LEAD"
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-PRESERVE-EMP",
        supervisor_id=str(supervisor["id"]),
        cost_center_id=str(source["id"]),
    ).json()
    frozen_snapshot = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-PRESERVE-GONE",
        cost_center_id=str(source["id"]),
    ).json()
    _terminate(client, normal_user_token_headers, frozen_snapshot)

    response = _migrate_batch(
        client, normal_user_token_headers, [employee], str(target["id"])
    )

    assert response.status_code == 200, response.text
    migrated = response.json()["data"][0]
    assert migrated["company"]["id"] == company["id"]
    assert migrated["department"]["id"] == department["id"]
    assert migrated["position"]["id"] == position["id"]
    assert migrated["supervisor"]["id"] == supervisor["id"]
    assert migrated["status"] == employee["status"]
    assert migrated["hire_date"] == employee["hire_date"]
    assert migrated["cost_center"]["id"] == target["id"]
    snapshot_after = _read_employee(client, normal_user_token_headers, frozen_snapshot)
    assert snapshot_after["status"] == "terminated"
    assert snapshot_after["cost_center"]["id"] == source["id"]
    assert snapshot_after["version"] == frozen_snapshot["version"] + 1


def test_batch_migration_is_all_or_nothing_when_one_employee_not_working(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="BATCH-STOPPED"
    )
    company_id = str(assignment[0]["id"])
    source = create_cost_center(
        client, normal_user_token_headers, company_id, "BATCH-STOPPED-SRC"
    ).json()
    target = create_cost_center(
        client, normal_user_token_headers, company_id, "BATCH-STOPPED-DST"
    ).json()
    working = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-STOPPED-A",
        cost_center_id=str(source["id"]),
    ).json()
    stopped = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-STOPPED-B",
        cost_center_id=str(source["id"]),
    ).json()
    _terminate(client, normal_user_token_headers, stopped)
    stopped_after = _read_employee(client, normal_user_token_headers, stopped)
    expected_versions = {
        str(employee["id"]): employee["version"]
        for employee in (working, stopped_after)
    }

    response = _migrate_batch(
        client, normal_user_token_headers, [working, stopped_after], str(target["id"])
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_NOT_WORKING"
    for employee in (working, stopped):
        current = _read_employee(client, normal_user_token_headers, employee)
        assert current["cost_center"]["id"] == source["id"]
        assert current["version"] == expected_versions[str(employee["id"])]


def test_batch_migration_rejects_stale_version_without_partial_update(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="BATCH-STALE"
    )
    company_id = str(assignment[0]["id"])
    source = create_cost_center(
        client, normal_user_token_headers, company_id, "BATCH-STALE-SRC"
    ).json()
    target = create_cost_center(
        client, normal_user_token_headers, company_id, "BATCH-STALE-DST"
    ).json()
    fresh = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-STALE-A",
        cost_center_id=str(source["id"]),
    ).json()
    renamed = client.patch(
        f"{EMPLOYEES_URL}{fresh['id']}",
        headers=normal_user_token_headers,
        json={"name": "并发改名", "version": fresh["version"]},
    )
    assert renamed.status_code == 200, renamed.text
    other = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-STALE-B",
        cost_center_id=str(source["id"]),
    ).json()
    expected_versions = {
        str(employee["id"]): client_get_version(
            client, normal_user_token_headers, str(employee["id"])
        )
        for employee in (fresh, other)
    }

    response = _migrate_batch(
        client, normal_user_token_headers, [fresh, other], str(target["id"])
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    for employee in (fresh, other):
        current = _read_employee(client, normal_user_token_headers, employee)
        assert current["cost_center"]["id"] == source["id"]
        assert current["version"] == expected_versions[str(employee["id"])]


def client_get_version(
    client: TestClient, headers: dict[str, str], employee_id: str
) -> int:
    return int(
        client.get(f"{EMPLOYEES_URL}{employee_id}", headers=headers).json()["version"]
    )


def test_batch_migration_rejects_unavailable_targets_as_a_whole(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="BATCH-TARGET"
    )
    company_id = str(assignment[0]["id"])
    source = create_cost_center(
        client, normal_user_token_headers, company_id, "BATCH-TARGET-SRC"
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-TARGET-EMP",
        cost_center_id=str(source["id"]),
    ).json()

    foreign_company = client.post(
        COMPANIES_URL,
        headers=normal_user_token_headers,
        json={"code": "BATCH-TARGET-FOREIGN", "name": "远川投资"},
    ).json()
    foreign_center = create_cost_center(
        client,
        normal_user_token_headers,
        str(foreign_company["id"]),
        "BATCH-TARGET-FOREIGN-CC",
    ).json()
    foreign_company_after = client.get(
        f"{COMPANIES_URL}{foreign_company['id']}", headers=normal_user_token_headers
    ).json()
    company_deactivated = client.post(
        f"{COMPANIES_URL}{foreign_company['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": foreign_company_after["version"]},
    )
    assert company_deactivated.status_code == 200, company_deactivated.text

    inactive_center = create_cost_center(
        client, normal_user_token_headers, company_id, "BATCH-TARGET-OFF"
    ).json()
    deactivated = client.post(
        f"{COST_CENTERS_URL}{inactive_center['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": inactive_center["version"]},
    )
    assert deactivated.status_code == 200, deactivated.text

    missing = client.post(
        BATCH_COST_URL,
        headers=normal_user_token_headers,
        json=_batch_payload([employee], "00000000-0000-0000-0000-000000000000"),
    )
    assert missing.status_code == 404, missing.text
    assert missing.json()["detail"]["code"] == "COST_CENTER_NOT_FOUND"

    inactive = _migrate_batch(
        client, normal_user_token_headers, [employee], str(inactive_center["id"])
    )
    assert inactive.status_code == 409, inactive.text
    assert inactive.json()["detail"]["code"] == "EMPLOYEE_COST_CENTER_INACTIVE"

    inactive_company = _migrate_batch(
        client,
        normal_user_token_headers,
        [employee],
        str(foreign_center["id"]),
    )
    assert inactive_company.status_code == 409, inactive_company.text
    assert inactive_company.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_INACTIVE"

    current = _read_employee(client, normal_user_token_headers, employee)
    assert current["cost_center"]["id"] == source["id"]
    assert current["version"] == employee["version"]


def test_batch_migration_rejects_unknown_employee_and_duplicates(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="BATCH-SHAPE"
    )
    employee = onboard_employee(
        client, normal_user_token_headers, assignment, code="BATCH-SHAPE-EMP"
    ).json()

    unknown = client.post(
        BATCH_COST_URL,
        headers=normal_user_token_headers,
        json={
            "employees": [
                {"employee_id": "00000000-0000-0000-0000-000000000000", "version": 1}
            ],
            "cost_center_id": None,
        },
    )
    assert unknown.status_code == 404, unknown.text
    assert unknown.json()["detail"]["code"] == "EMPLOYEE_NOT_FOUND"

    duplicate = client.post(
        BATCH_COST_URL,
        headers=normal_user_token_headers,
        json={
            "employees": [
                {"employee_id": employee["id"], "version": employee["version"]},
                {"employee_id": employee["id"], "version": employee["version"]},
            ],
            "cost_center_id": None,
        },
    )
    assert duplicate.status_code == 422, duplicate.text

    empty = client.post(
        BATCH_COST_URL,
        headers=normal_user_token_headers,
        json={"employees": [], "cost_center_id": None},
    )
    assert empty.status_code == 422, empty.text


def test_batch_migration_rolls_back_a_midway_failure(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="BATCH-ROLLBACK"
    )
    company_id = str(assignment[0]["id"])
    source = create_cost_center(
        client, normal_user_token_headers, company_id, "BATCH-ROLLBACK-SRC"
    ).json()
    target = create_cost_center(
        client, normal_user_token_headers, company_id, "BATCH-ROLLBACK-DST"
    ).json()
    first = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-ROLLBACK-A",
        cost_center_id=str(source["id"]),
    ).json()
    second = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-ROLLBACK-B",
        cost_center_id=str(source["id"]),
    ).json()

    # Corrupt the second row only: the first row's write is already applied
    # inside the statement when the guard fires, so the rollback proves that
    # the batch never keeps a partial update.
    with company_engine.begin() as connection:
        connection.execute(
            text(
                "CREATE OR REPLACE FUNCTION batch_midway_guard() "
                "RETURNS trigger AS $$ "
                "BEGIN NEW.status := 'ghost'; RETURN NEW; END; "
                "$$ LANGUAGE plpgsql"
            )
        )
        connection.execute(
            text(
                "CREATE TRIGGER batch_midway_guard "
                "BEFORE UPDATE ON employee FOR EACH ROW "
                "WHEN (NEW.code_key = 'batch-rollback-b') "
                "EXECUTE FUNCTION batch_midway_guard()"
            )
        )

    response = _migrate_batch(
        client, normal_user_token_headers, [first, second], str(target["id"])
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_CONSTRAINT_CONFLICT"
    for employee in (first, second):
        current = _read_employee(client, normal_user_token_headers, employee)
        assert current["cost_center"]["id"] == source["id"]
        assert current["version"] == employee["version"]
    assert (
        client.get(
            f"{COST_CENTERS_URL}{target['id']}", headers=normal_user_token_headers
        ).status_code
        == 200
    )


def test_batch_migration_rechecks_after_waiting_for_the_company_lock(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="BATCH-RACE"
    )
    company_id = str(assignment[0]["id"])
    source = create_cost_center(
        client, normal_user_token_headers, company_id, "BATCH-RACE-SRC"
    ).json()
    target = create_cost_center(
        client, normal_user_token_headers, company_id, "BATCH-RACE-DST"
    ).json()
    waiting = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-RACE-A",
        cost_center_id=str(source["id"]),
    ).json()
    moved = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-RACE-B",
        cost_center_id=str(source["id"]),
    ).json()

    batch_response, edit_response = run_after_other_command(
        engine=company_engine,
        waiting_command=lambda: _migrate_batch(
            client, normal_user_token_headers, [waiting, moved], str(target["id"])
        ),
        other_command=lambda: client.patch(
            f"{EMPLOYEES_URL}{moved['id']}",
            headers=normal_user_token_headers,
            json={"name": "等待期间已提交", "version": moved["version"]},
        ),
    )

    assert edit_response.status_code == 200, edit_response.text
    assert batch_response.status_code == 409, batch_response.text
    assert batch_response.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    for employee in (waiting, moved):
        current = _read_employee(client, normal_user_token_headers, employee)
        assert current["cost_center"]["id"] == source["id"]


def test_snapshot_reference_keeps_deleting_the_source_blocked_after_batch(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="BATCH-KEEPSRC"
    )
    company_id = str(assignment[0]["id"])
    source = create_cost_center(
        client, normal_user_token_headers, company_id, "BATCH-KEEPSRC-SRC"
    ).json()
    target = create_cost_center(
        client, normal_user_token_headers, company_id, "BATCH-KEEPSRC-DST"
    ).json()
    working = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-KEEPSRC-A",
        cost_center_id=str(source["id"]),
    ).json()
    frozen = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="BATCH-KEEPSRC-GONE",
        cost_center_id=str(source["id"]),
    ).json()
    _terminate(client, normal_user_token_headers, frozen)

    migrated = _migrate_batch(
        client, normal_user_token_headers, [working], str(target["id"])
    )
    assert migrated.status_code == 200, migrated.text

    still_protected = client.request(
        "DELETE",
        f"{COST_CENTERS_URL}{source['id']}",
        headers=normal_user_token_headers,
        json={"version": source["version"]},
    )
    assert still_protected.status_code == 409, still_protected.text
    assert still_protected.json()["detail"]["code"] == "COST_CENTER_DELETE_PROTECTED"
    kept = client.get(
        f"{COST_CENTERS_URL}{source['id']}", headers=normal_user_token_headers
    )
    assert kept.status_code == 200, kept.text
    assert kept.json()["version"] == source["version"]


def test_batch_migration_requires_authentication(client: TestClient) -> None:
    response = client.post(
        BATCH_COST_URL,
        json={
            "employees": [
                {"employee_id": "00000000-0000-0000-0000-000000000000", "version": 1}
            ],
            "cost_center_id": None,
        },
    )
    assert response.status_code == 401, response.text
