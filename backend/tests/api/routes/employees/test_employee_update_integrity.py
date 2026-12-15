from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import Engine

from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)


def test_update_commit_time_foreign_key_failure_rolls_back_every_field(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="UPDATE-ROLLBACK-SUPERVISOR",
    ).json()
    created = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="UPDATE-ROLLBACK-EMPLOYEE",
    ).json()
    employee_url = f"{EMPLOYEES_URL}{created['id']}"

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
                "DELETE FROM employee WHERE id = %s::uuid", (supervisor["id"],)
            )

    event.listen(
        company_engine,
        "before_cursor_execute",
        delete_supervisor_before_employee_update,
    )
    try:
        rejected = client.patch(
            employee_url,
            headers=normal_user_token_headers,
            json={
                "name": "不能部分提交",
                "supervisor_id": supervisor["id"],
                "version": 1,
            },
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
    assert client.get(employee_url, headers=normal_user_token_headers).json() == created
    supervisor_after_rollback = client.get(
        f"{EMPLOYEES_URL}{supervisor['id']}", headers=normal_user_token_headers
    )
    assert supervisor_after_rollback.status_code == 200, supervisor_after_rollback.text

    recovered = client.patch(
        employee_url,
        headers=normal_user_token_headers,
        json={
            "name": "回滚后重试",
            "supervisor_id": supervisor["id"],
            "version": 1,
        },
    )
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["name"] == "回滚后重试"
    assert recovered.json()["supervisor"]["id"] == supervisor["id"]
    assert recovered.json()["version"] == 2
