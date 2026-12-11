import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient
from httpx import Response

from app.core.config import settings

COMPANIES_URL = f"{settings.API_V1_STR}/administrative/companies/"


def create_company(
    client: TestClient,
    headers: dict[str, str],
    code: object,
    name: str = "远川科技",
) -> Response:
    return client.post(
        COMPANIES_URL, headers=headers, json={"code": code, "name": name}
    )


def read_companies(client: TestClient, headers: dict[str, str]) -> Response:
    return client.get(COMPANIES_URL, headers=headers)


def test_active_user_can_create_and_list_company(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    response = create_company(client, normal_user_token_headers, "YC-01")

    assert response.status_code == 201, response.text
    created = response.json()
    assert uuid.UUID(created["id"]).version == 7
    assert created == {
        "id": created["id"],
        "code": "YC-01",
        "name": "远川科技",
        "is_active": True,
    }

    response = read_companies(client, normal_user_token_headers)

    assert response.status_code == 200, response.text
    assert response.json() == {"data": [created], "count": 1}


def test_company_code_allocation_uses_normalized_comparison_key(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    response = create_company(
        client, normal_user_token_headers, "\u2003Cafe\u0301  Global\u00a0"
    )

    assert response.status_code == 201, response.text
    assert response.json()["code"] == "Café  Global"

    response = create_company(
        client, normal_user_token_headers, "CAFÉ  GLOBAL", "星澜制造"
    )

    assert response.status_code == 409, response.text
    assert response.json() == {
        "detail": {
            "code": "ADMIN_ORG_COMPANY_CODE_CONFLICT",
            "message": "Company code is already in use",
        }
    }
    assert "duplicate key" not in response.text

    response = read_companies(client, normal_user_token_headers)
    assert response.json()["count"] == 1
    assert response.json()["data"][0]["name"] == "远川科技"


def test_blank_or_non_string_company_code_is_a_validation_error(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    for code in ["\u2003\u00a0", 123]:
        response = create_company(client, normal_user_token_headers, code)
        assert response.status_code == 422, response.text

    response = read_companies(client, normal_user_token_headers)
    assert response.json() == {"data": [], "count": 0}


def test_unauthenticated_requests_cannot_read_or_write_companies(
    client: TestClient,
) -> None:
    write = client.post(COMPANIES_URL, json={"code": "PRIVATE-01", "name": "远川科技"})
    read = client.get(COMPANIES_URL)

    assert write.status_code == 401
    assert read.status_code == 401


def test_same_name_and_non_normalized_distinct_codes_are_allowed(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    first = create_company(client, normal_user_token_headers, "FULL-Ａ")
    second = create_company(client, normal_user_token_headers, "FULL-A")
    homoglyph = create_company(client, normal_user_token_headers, "FULL-Α")

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert homoglyph.status_code == 201, homoglyph.text
    assert first.json()["name"] == second.json()["name"] == "远川科技"
    assert len({first.json()["id"], second.json()["id"], homoglyph.json()["id"]}) == 3


def test_company_list_uses_natural_digit_order(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    for code in ["CO-2", "CO-10", "CO-1", "CO-02", "CO-001"]:
        response = create_company(client, normal_user_token_headers, code)
        assert response.status_code == 201, response.text

    response = read_companies(client, normal_user_token_headers)

    assert [item["code"] for item in response.json()["data"]] == [
        "CO-001",
        "CO-1",
        "CO-02",
        "CO-2",
        "CO-10",
    ]


def test_concurrent_allocation_has_one_winner_and_stable_conflict(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    barrier = Barrier(2)

    def allocate(name: str) -> int:
        barrier.wait()
        response = create_company(client, normal_user_token_headers, "Race-01", name)
        assert "duplicate key" not in response.text
        if response.status_code == 409:
            assert response.json()["detail"]["code"] == (
                "ADMIN_ORG_COMPANY_CODE_CONFLICT"
            )
        return int(response.status_code)

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(allocate, ["远川科技", "星澜制造"]))

    assert sorted(statuses) == [201, 409]
    response = read_companies(client, normal_user_token_headers)
    assert response.json()["count"] == 1
