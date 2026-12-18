import uuid

from fastapi.testclient import TestClient

from tests.api.routes.employees.test_employees import EMPLOYEES_URL


def test_unauthenticated_requests_cannot_read_or_onboard_employees(
    client: TestClient,
) -> None:
    responses = [
        client.post(
            EMPLOYEES_URL,
            json={
                "code": "PRIVATE-EMPLOYEE",
                "name": "林岚",
                "gender": None,
                "status": "probation",
                "hire_date": "2026-01-01",
                "company_id": str(uuid.uuid7()),
                "department_id": str(uuid.uuid7()),
                "position_id": str(uuid.uuid7()),
                "supervisor_id": None,
                "cost_center_id": None,
            },
        ),
        client.get(EMPLOYEES_URL),
        client.get(f"{EMPLOYEES_URL}{uuid.uuid7()}"),
        client.patch(
            f"{EMPLOYEES_URL}{uuid.uuid7()}",
            json={"name": "不可写入", "version": 1},
        ),
        client.post(f"{EMPLOYEES_URL}{uuid.uuid7()}/confirm", json={"version": 1}),
        client.post(
            f"{EMPLOYEES_URL}{uuid.uuid7()}/terminate",
            json={"termination_date": "2026-01-01", "version": 1},
        ),
        client.post(
            f"{EMPLOYEES_URL}{uuid.uuid7()}/transfer",
            json={
                "company_id": str(uuid.uuid7()),
                "department_id": str(uuid.uuid7()),
                "position_id": str(uuid.uuid7()),
                "supervisor_id": None,
                "version": 1,
            },
        ),
    ]

    for response in responses:
        assert response.status_code == 401, response.text
