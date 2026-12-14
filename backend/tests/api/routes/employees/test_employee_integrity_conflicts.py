from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import Engine

from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)


def test_commit_time_foreign_key_failure_is_stable_and_rolls_back(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="SUPERVISOR-COMMIT-RACE",
    ).json()

    def delete_supervisor_before_employee_insert(
        _connection: object,
        cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        if statement.lstrip().upper().startswith("INSERT INTO EMPLOYEE "):
            cursor.execute(  # type: ignore[attr-defined]
                "DELETE FROM employee WHERE id = %s::uuid", (supervisor["id"],)
            )

    event.listen(
        company_engine, "before_cursor_execute", delete_supervisor_before_employee_insert
    )
    try:
        rejected = onboard_employee(
            client,
            normal_user_token_headers,
            assignment,
            code="COMMIT-RACE-EMPLOYEE",
            supervisor_id=supervisor["id"],
        )
    finally:
        event.remove(
            company_engine,
            "before_cursor_execute",
            delete_supervisor_before_employee_insert,
        )

    assert rejected.status_code == 409, rejected.text
    assert rejected.json()["detail"]["code"] == "EMPLOYEE_CONSTRAINT_CONFLICT"
    assert "foreign key" not in rejected.text.lower()

    supervisor_after_rollback = client.get(
        f"{EMPLOYEES_URL}{supervisor['id']}", headers=normal_user_token_headers
    )
    assert supervisor_after_rollback.status_code == 200, supervisor_after_rollback.text
    recovered = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="commit-race-employee",
        supervisor_id=supervisor["id"],
    )
    assert recovered.status_code == 201, recovered.text
