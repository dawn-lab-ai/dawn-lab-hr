import uuid

from fastapi.testclient import TestClient
from httpx import Response

from app.core.config import settings

COMPANIES_URL = f"{settings.API_V1_STR}/administrative/companies/"
POSITIONS_URL = f"{settings.API_V1_STR}/positions/"


def create_company(
    client: TestClient, headers: dict[str, str], code: str = "YC-POS"
) -> dict[str, object]:
    response = client.post(
        COMPANIES_URL,
        headers=headers,
        json={"code": code, "name": "远川科技"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_position(
    client: TestClient,
    headers: dict[str, str],
    company_id: str,
    code: object,
    *,
    name: str = "产品负责人",
) -> Response:
    return client.post(
        POSITIONS_URL,
        headers=headers,
        json={"company_id": company_id, "code": code, "name": name},
    )


def test_create_read_and_ordinary_edit_keep_company_and_identity_fixed(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    created_response = create_position(
        client, normal_user_token_headers, company_id, "POS-01"
    )

    assert created_response.status_code == 201, created_response.text
    created = created_response.json()
    assert uuid.UUID(created["id"]).version == 7
    assert created == {
        "id": created["id"],
        "company_id": company_id,
        "code": "POS-01",
        "name": "产品负责人",
        "is_active": True,
        "version": 1,
    }
    position_url = f"{POSITIONS_URL}{created['id']}"

    detail = client.get(position_url, headers=normal_user_token_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json() == created

    edited_response = client.patch(
        position_url,
        headers=normal_user_token_headers,
        json={"name": "高级产品负责人", "version": 1},
    )
    assert edited_response.status_code == 200, edited_response.text
    edited = edited_response.json()
    assert edited == {**created, "name": "高级产品负责人", "version": 2}
    assert client.get(position_url, headers=normal_user_token_headers).json() == edited


def test_same_name_positions_list_in_natural_code_order(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    codes = ["POS-2", "POS-10", "POS-1", "POS-02", "POS-001", "POS-２", "POS-A"]
    for code in codes:
        response = create_position(
            client, normal_user_token_headers, company_id, code, name="共享职位"
        )
        assert response.status_code == 201, response.text

    listed = client.get(
        POSITIONS_URL,
        headers=normal_user_token_headers,
        params={"company_id": company_id},
    )

    assert listed.status_code == 200, listed.text
    assert listed.json()["count"] == len(codes)
    assert [item["code"] for item in listed.json()["data"]] == [
        "POS-001",
        "POS-1",
        "POS-02",
        "POS-2",
        "POS-10",
        "POS-A",
        "POS-２",
    ]
    assert {item["name"] for item in listed.json()["data"]} == {"共享职位"}
    assert len({item["id"] for item in listed.json()["data"]}) == len(codes)

    missing_filter = client.get(POSITIONS_URL, headers=normal_user_token_headers)
    assert missing_filter.status_code == 422, missing_filter.text
