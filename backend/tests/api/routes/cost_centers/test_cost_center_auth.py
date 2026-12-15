import uuid

from fastapi.testclient import TestClient

from tests.api.routes.cost_centers.test_cost_centers import COST_CENTERS_URL


def test_unauthenticated_requests_cannot_read_or_write_cost_centers(
    client: TestClient,
) -> None:
    company_id = str(uuid.uuid7())
    cost_center_url = f"{COST_CENTERS_URL}{uuid.uuid7()}"
    responses = [
        client.post(
            COST_CENTERS_URL,
            json={
                "company_id": company_id,
                "code": "PRIVATE-01",
                "name": "研发成本",
                "parent_id": None,
                "sort_order": 0,
            },
        ),
        client.get(COST_CENTERS_URL, params={"company_id": company_id}),
        client.get(
            f"{COST_CENTERS_URL}resolve/",
            params={"company_id": company_id, "code": "PRIVATE-01"},
        ),
        client.get(cost_center_url),
        client.patch(
            cost_center_url,
            json={"note": None, "name": "新名称", "sort_order": 0, "version": 1},
        ),
        client.post(
            f"{cost_center_url}/code", json={"code": "PRIVATE-02", "version": 1}
        ),
        client.post(
            f"{cost_center_url}/parent", json={"parent_id": None, "version": 1}
        ),
        client.post(
            f"{cost_center_url}/manager", json={"manager_id": None, "version": 1}
        ),
        client.post(f"{cost_center_url}/deactivate", json={"version": 1}),
        client.post(f"{cost_center_url}/reactivate", json={"version": 1}),
        client.request("DELETE", cost_center_url, json={"version": 1}),
    ]

    for response in responses:
        assert response.status_code == 401, response.text
