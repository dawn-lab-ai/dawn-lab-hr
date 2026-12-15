import uuid

from fastapi.testclient import TestClient

from tests.api.routes.departments.test_departments import DEPARTMENTS_URL


def test_unauthenticated_requests_cannot_read_or_write_departments(
    client: TestClient,
) -> None:
    company_id = str(uuid.uuid7())
    department_url = f"{DEPARTMENTS_URL}{uuid.uuid7()}"
    responses = [
        client.post(
            DEPARTMENTS_URL,
            json={
                "company_id": company_id,
                "code": "PRIVATE-01",
                "name": "研发部",
                "parent_id": None,
                "sort_order": 0,
            },
        ),
        client.get(DEPARTMENTS_URL, params={"company_id": company_id}),
        client.get(
            f"{DEPARTMENTS_URL}resolve/",
            params={"company_id": company_id, "code": "PRIVATE-01"},
        ),
        client.get(department_url),
        client.patch(
            department_url, json={"name": "新名称", "sort_order": 0, "version": 1}
        ),
        client.post(
            f"{department_url}/code", json={"code": "PRIVATE-02", "version": 1}
        ),
        client.post(f"{department_url}/parent", json={"parent_id": None, "version": 1}),
        client.post(
            f"{department_url}/manager", json={"manager_id": None, "version": 1}
        ),
        client.post(f"{department_url}/deactivate", json={"version": 1}),
        client.post(f"{department_url}/reactivate", json={"version": 1}),
        client.request("DELETE", department_url, json={"version": 1}),
    ]

    for response in responses:
        assert response.status_code == 401, response.text
