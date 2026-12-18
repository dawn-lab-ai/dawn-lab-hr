import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError

from tests.api.routes.employees.test_employee_transfer import transfer_employee
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)


def test_transfer_commit_time_failure_rolls_back_employee_and_related_rows(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-ROLLBACK-SOURCE"
    )
    target = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-ROLLBACK-TARGET"
    )
    target_supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        target,
        code="TRANSFER-ROLLBACK-SUPERVISOR",
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        source,
        code="TRANSFER-ROLLBACK-EMPLOYEE",
        status="active",
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    before = client.get(employee_url, headers=normal_user_token_headers).json()

    def delete_supervisor_before_employee_update(
        _connection: object,
        cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        if statement.lstrip().upper().startswith("UPDATE EMPLOYEE "):
            cursor.execute(  # type: ignore[attr-defined]
                "DELETE FROM employee WHERE id = %s::uuid", (target_supervisor["id"],)
            )

    event.listen(
        company_engine,
        "before_cursor_execute",
        delete_supervisor_before_employee_update,
    )
    try:
        rejected = transfer_employee(
            client,
            normal_user_token_headers,
            employee,
            target,
            supervisor_id=target_supervisor["id"],
        )
    finally:
        event.remove(
            company_engine,
            "before_cursor_execute",
            delete_supervisor_before_employee_update,
        )

    assert rejected.status_code == 409, rejected.text
    assert rejected.json()["detail"]["code"] == "EMPLOYEE_CONSTRAINT_CONFLICT"
    assert "foreign key" not in rejected.text.lower()
    assert client.get(employee_url, headers=normal_user_token_headers).json() == before
    supervisor_after_rollback = client.get(
        f"{EMPLOYEES_URL}{target_supervisor['id']}",
        headers=normal_user_token_headers,
    )
    assert supervisor_after_rollback.status_code == 200, supervisor_after_rollback.text

    recovered = transfer_employee(
        client,
        normal_user_token_headers,
        employee,
        target,
        supervisor_id=target_supervisor["id"],
    )
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["company"] == target[0]
    assert recovered.json()["supervisor"]["id"] == target_supervisor["id"]
    assert recovered.json()["version"] == 2


@pytest.mark.parametrize("sqlstate", ["40001", "40P01"])
def test_transfer_retries_one_transient_failure_as_a_whole_transaction(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
    sqlstate: str,
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-RETRY-SOURCE"
    )
    target = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-RETRY-TARGET"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        source,
        code="TRANSFER-RETRY-EMPLOYEE",
        status="active",
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    failures = 0

    def fail_first_employee_update_with_serialization_error(
        connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        nonlocal failures
        if statement.lstrip().upper().startswith("UPDATE EMPLOYEE ") and failures == 0:
            failures += 1
            connection.execute(  # type: ignore[attr-defined]
                text(
                    "DO $$ BEGIN RAISE EXCEPTION 'retry transfer' "
                    f"USING ERRCODE = '{sqlstate}'; END $$;"
                )
            )

    event.listen(
        company_engine,
        "before_cursor_execute",
        fail_first_employee_update_with_serialization_error,
    )
    try:
        response = transfer_employee(
            client, normal_user_token_headers, employee, target
        )
    finally:
        event.remove(
            company_engine,
            "before_cursor_execute",
            fail_first_employee_update_with_serialization_error,
        )

    assert failures == 1
    assert response.status_code == 200, response.text
    assert response.json()["company"] == target[0]
    assert response.json()["version"] == 2
    assert client.get(employee_url, headers=normal_user_token_headers).json() == (
        response.json()
    )


def test_transfer_stops_after_three_transient_attempts_without_partial_changes(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    source = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-RETRY-LIMIT-SOURCE"
    )
    target = create_administrative_assignment(
        client, normal_user_token_headers, company_code="TRANSFER-RETRY-LIMIT-TARGET"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        source,
        code="TRANSFER-RETRY-LIMIT-EMPLOYEE",
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    before = client.get(employee_url, headers=normal_user_token_headers).json()
    failures = 0

    def fail_every_employee_update(
        connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        nonlocal failures
        if statement.lstrip().upper().startswith("UPDATE EMPLOYEE "):
            failures += 1
            connection.execute(  # type: ignore[attr-defined]
                text(
                    "DO $$ BEGIN RAISE EXCEPTION 'keep retrying transfer' "
                    "USING ERRCODE = '40001'; END $$;"
                )
            )

    event.listen(company_engine, "before_cursor_execute", fail_every_employee_update)
    try:
        with pytest.raises(DBAPIError):
            transfer_employee(client, normal_user_token_headers, employee, target)
    finally:
        event.remove(
            company_engine, "before_cursor_execute", fail_every_employee_update
        )

    assert failures == 3
    assert client.get(employee_url, headers=normal_user_token_headers).json() == before
