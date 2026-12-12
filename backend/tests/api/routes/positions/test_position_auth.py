import uuid

from fastapi.testclient import TestClient

from tests.api.routes.positions.test_positions import POSITIONS_URL


def test_unauthenticated_requests_cannot_read_or_write_positions(
    client: TestClient,
) -> None:
    company_id = str(uuid.uuid7())
    position_url = f"{POSITIONS_URL}{uuid.uuid7()}"
    responses = [
        client.post(
            POSITIONS_URL,
            json={"company_id": company_id, "code": "PRIVATE-01", "name": "产品负责人"},
        ),
        client.get(POSITIONS_URL, params={"company_id": company_id}),
        client.get(
            f"{POSITIONS_URL}resolve/",
            params={"company_id": company_id, "code": "PRIVATE-01"},
        ),
        client.get(position_url),
        client.patch(position_url, json={"name": "新名称", "version": 1}),
        client.post(f"{position_url}/code", json={"code": "PRIVATE-02", "version": 1}),
        client.post(f"{position_url}/deactivate", json={"version": 1}),
        client.post(f"{position_url}/reactivate", json={"version": 1}),
        client.request("DELETE", position_url, json={"version": 1}),
    ]

    for response in responses:
        assert response.status_code == 401, response.text
