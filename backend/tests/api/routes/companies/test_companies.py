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
        "version": 1,
    }

    response = read_companies(client, normal_user_token_headers)

    assert response.status_code == 200, response.text
    assert response.json() == {"data": [created], "count": 1}


def test_operator_can_read_and_edit_company_without_changing_identity_or_code(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    created_response = create_company(client, normal_user_token_headers, "YC-EDIT")
    assert created_response.status_code == 201, created_response.text
    created = created_response.json()
    company_url = f"{COMPANIES_URL}{created['id']}"

    detail_response = client.get(company_url, headers=normal_user_token_headers)
    assert detail_response.status_code == 200, detail_response.text
    assert detail_response.json() == created

    edit_response = client.patch(
        company_url,
        headers=normal_user_token_headers,
        json={"name": "星澜制造", "version": created["version"]},
    )
    assert edit_response.status_code == 200, edit_response.text
    edited = edit_response.json()
    assert edited == {
        "id": created["id"],
        "code": "YC-EDIT",
        "name": "星澜制造",
        "is_active": True,
        "version": 2,
    }

    assert client.get(company_url, headers=normal_user_token_headers).json() == edited
    assert read_companies(client, normal_user_token_headers).json() == {
        "data": [edited],
        "count": 1,
    }


def test_stale_company_edit_returns_conflict_and_preserves_current_view(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    created = create_company(
        client, normal_user_token_headers, "YC-STALE"
    ).json()
    company_url = f"{COMPANIES_URL}{created['id']}"
    first = client.patch(
        company_url,
        headers=normal_user_token_headers,
        json={"name": "星澜制造", "version": 1},
    )
    assert first.status_code == 200, first.text

    stale = client.patch(
        company_url,
        headers=normal_user_token_headers,
        json={"name": "晨星集团", "version": 1},
    )
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_VERSION_CONFLICT"
    assert client.get(company_url, headers=normal_user_token_headers).json() == (
        first.json()
    )


def test_company_deactivation_and_reactivation_only_change_own_status(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    created = create_company(client, normal_user_token_headers, "YC-STATUS").json()
    company_url = f"{COMPANIES_URL}{created['id']}"

    deactivated = client.post(
        f"{company_url}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json() == {
        "id": created["id"],
        "code": "YC-STATUS",
        "name": "远川科技",
        "is_active": False,
        "version": 2,
    }

    stale = client.post(
        f"{company_url}/reactivate",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_VERSION_CONFLICT"

    reactivated = client.post(
        f"{company_url}/reactivate",
        headers=normal_user_token_headers,
        json={"version": 2},
    )
    assert reactivated.status_code == 200, reactivated.text
    assert reactivated.json() == {
        "id": created["id"],
        "code": "YC-STATUS",
        "name": "远川科技",
        "is_active": True,
        "version": 3,
    }


def test_company_delete_requires_current_version_and_never_releases_codes(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    created = create_company(client, normal_user_token_headers, "YC-DELETE").json()
    company_url = f"{COMPANIES_URL}{created['id']}"
    corrected = client.post(
        f"{company_url}/code",
        headers=normal_user_token_headers,
        json={"code": "YC-DELETED", "version": 1},
    )
    assert corrected.status_code == 200, corrected.text

    stale = client.request(
        "DELETE",
        company_url,
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_VERSION_CONFLICT"

    deleted = client.request(
        "DELETE",
        company_url,
        headers=normal_user_token_headers,
        json={"version": 2},
    )
    assert deleted.status_code == 204, deleted.text
    assert client.get(company_url, headers=normal_user_token_headers).status_code == 404
    for historical_code in ["YC-DELETE", "YC-DELETED"]:
        lookup = client.get(
            f"{COMPANIES_URL}resolve/",
            headers=normal_user_token_headers,
            params={"code": historical_code},
        )
        assert lookup.status_code == 404, lookup.text
        reused = create_company(
            client, normal_user_token_headers, historical_code.lower(), "星澜制造"
        )
        assert reused.status_code == 409, reused.text
        assert reused.json()["detail"]["code"] == (
            "ADMIN_ORG_COMPANY_CODE_CONFLICT"
        )


def test_company_code_correction_retires_old_key_without_alias_resolution(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    created = create_company(
        client, normal_user_token_headers, "\u2003Cafe\u0301  01\u00a0"
    ).json()
    company_url = f"{COMPANIES_URL}{created['id']}"

    equivalent = client.post(
        f"{company_url}/code",
        headers=normal_user_token_headers,
        json={"code": "CAFÉ  01", "version": 1},
    )
    assert equivalent.status_code == 200, equivalent.text
    assert equivalent.json()["code"] == "CAFÉ  01"
    assert equivalent.json()["id"] == created["id"]
    assert equivalent.json()["version"] == 2

    stale = client.post(
        f"{company_url}/code",
        headers=normal_user_token_headers,
        json={"code": "STALE-OVERWRITE", "version": 1},
    )
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_VERSION_CONFLICT"
    assert client.get(company_url, headers=normal_user_token_headers).json() == (
        equivalent.json()
    )

    corrected = client.post(
        f"{company_url}/code",
        headers=normal_user_token_headers,
        json={"code": "YC-02", "version": 2},
    )
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()["code"] == "YC-02"
    assert corrected.json()["name"] == "远川科技"
    assert corrected.json()["version"] == 3

    old_lookup = client.get(
        f"{COMPANIES_URL}resolve/",
        headers=normal_user_token_headers,
        params={"code": "cafe\u0301  01"},
    )
    assert old_lookup.status_code == 404, old_lookup.text
    assert old_lookup.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_NOT_FOUND"
    current_lookup = client.get(
        f"{COMPANIES_URL}resolve/",
        headers=normal_user_token_headers,
        params={"code": "yc-02"},
    )
    assert current_lookup.status_code == 200, current_lookup.text
    assert current_lookup.json() == corrected.json()

    for historical_code in ["cafe\u0301  01", "yc-02"]:
        reused = create_company(
            client, normal_user_token_headers, historical_code, "星澜制造"
        )
        assert reused.status_code == 409, reused.text
        assert reused.json()["detail"]["code"] == (
            "ADMIN_ORG_COMPANY_CODE_CONFLICT"
        )


def test_company_code_correction_rejects_any_occupied_comparison_key(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    create_company(client, normal_user_token_headers, "Café-TAKEN")
    created = create_company(client, normal_user_token_headers, "YC-AVAILABLE").json()

    conflict = client.post(
        f"{COMPANIES_URL}{created['id']}/code",
        headers=normal_user_token_headers,
        json={"code": "cafe\u0301-taken", "version": 1},
    )
    assert conflict.status_code == 409, conflict.text
    assert conflict.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_CODE_CONFLICT"
    current = client.get(
        f"{COMPANIES_URL}{created['id']}", headers=normal_user_token_headers
    )
    assert current.json() == created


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


def test_company_code_lookup_validates_normalized_input(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    code = "X" * 100
    created = create_company(client, normal_user_token_headers, code)
    assert created.status_code == 201, created.text

    lookup = client.get(
        f"{COMPANIES_URL}resolve/",
        headers=normal_user_token_headers,
        params={"code": f"\u2003{code}\u00a0"},
    )
    assert lookup.status_code == 200, lookup.text
    assert lookup.json() == created.json()

    blank = client.get(
        f"{COMPANIES_URL}resolve/",
        headers=normal_user_token_headers,
        params={"code": "\u2003\u00a0"},
    )
    assert blank.status_code == 422, blank.text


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
    company_url = f"{COMPANIES_URL}{uuid.uuid7()}"
    responses = [
        client.post(
            COMPANIES_URL, json={"code": "PRIVATE-01", "name": "远川科技"}
        ),
        client.get(COMPANIES_URL),
        client.get(company_url),
        client.get(f"{COMPANIES_URL}resolve/", params={"code": "PRIVATE-01"}),
        client.patch(company_url, json={"name": "星澜制造", "version": 1}),
        client.post(
            f"{company_url}/code", json={"code": "PRIVATE-02", "version": 1}
        ),
        client.post(f"{company_url}/deactivate", json={"version": 1}),
        client.post(f"{company_url}/reactivate", json={"version": 1}),
        client.request("DELETE", company_url, json={"version": 1}),
    ]

    for response in responses:
        assert response.status_code == 401, response.text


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


def test_company_codes_preserve_zero_width_and_internal_whitespace(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    codes = ["ZERO\u200b-1", "ZERO-1", "SPACE 1", "SPACE  1"]
    for code in codes:
        response = create_company(client, normal_user_token_headers, code)
        assert response.status_code == 201, response.text
        assert response.json()["code"] == code

    response = read_companies(client, normal_user_token_headers)
    assert response.status_code == 200, response.text
    assert {item["code"] for item in response.json()["data"]} == set(codes)
    assert len({item["id"] for item in response.json()["data"]}) == len(codes)


def test_company_list_uses_natural_digit_order(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    for code in ["CO-2", "CO-10", "CO-1", "CO-02", "CO-001", "CO-２", "CO-A"]:
        response = create_company(client, normal_user_token_headers, code)
        assert response.status_code == 201, response.text

    response = read_companies(client, normal_user_token_headers)

    assert [item["code"] for item in response.json()["data"]] == [
        "CO-001",
        "CO-1",
        "CO-02",
        "CO-2",
        "CO-10",
        "CO-A",
        "CO-２",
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


def test_concurrent_company_edits_have_one_winner_and_one_version_conflict(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    created = create_company(client, normal_user_token_headers, "RACE-EDIT").json()
    company_url = f"{COMPANIES_URL}{created['id']}"
    barrier = Barrier(2)

    def edit(name: str) -> Response:
        barrier.wait()
        return client.patch(
            company_url,
            headers=normal_user_token_headers,
            json={"name": name, "version": 1},
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(edit, ["远川科技", "星澜制造"]))

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_VERSION_CONFLICT"
    winner = next(response for response in responses if response.status_code == 200)
    current = client.get(company_url, headers=normal_user_token_headers)
    assert current.json() == winner.json()
    assert current.json()["version"] == 2


def test_concurrent_code_corrections_have_one_unique_key_winner(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    companies = [
        create_company(client, normal_user_token_headers, code).json()
        for code in ["RACE-CORRECT-A", "RACE-CORRECT-B"]
    ]
    barrier = Barrier(2)

    def correct(company: dict[str, object]) -> Response:
        barrier.wait()
        return client.post(
            f"{COMPANIES_URL}{company['id']}/code",
            headers=normal_user_token_headers,
            json={"code": "Race-Target", "version": 1},
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(correct, companies))

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_CODE_CONFLICT"
    assert "duplicate key" not in loser.text
    current = read_companies(client, normal_user_token_headers).json()["data"]
    assert sum(item["code"] == "Race-Target" for item in current) == 1
    assert sum(item["version"] == 2 for item in current) == 1
    assert create_company(
        client, normal_user_token_headers, "race-target", "星澜制造"
    ).status_code == 409
