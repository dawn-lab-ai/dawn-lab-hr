from fastapi.testclient import TestClient

from app.core.config import settings
from tests.api.routes.positions.test_positions import (
    POSITIONS_URL,
    create_company,
    create_position,
)

COMPANIES_URL = f"{settings.API_V1_STR}/administrative/companies/"
DEPARTMENTS_URL = f"{settings.API_V1_STR}/administrative/departments/"


def test_status_changes_are_local_and_delete_never_releases_codes(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    department_response = client.post(
        DEPARTMENTS_URL,
        headers=normal_user_token_headers,
        json={
            "company_id": company_id,
            "code": "DEPT-UNCHANGED",
            "name": "研发部",
            "parent_id": None,
            "sort_order": 0,
        },
    )
    assert department_response.status_code == 201, department_response.text
    department = department_response.json()
    created = create_position(
        client, normal_user_token_headers, company_id, "POS-STATUS"
    ).json()
    position_url = f"{POSITIONS_URL}{created['id']}"

    deactivated = client.post(
        f"{position_url}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json() == {**created, "is_active": False, "version": 2}
    assert (
        client.get(
            f"{COMPANIES_URL}{company_id}", headers=normal_user_token_headers
        ).json()["is_active"]
        is True
    )
    assert (
        client.get(
            f"{DEPARTMENTS_URL}{department['id']}", headers=normal_user_token_headers
        ).json()
        == department
    )

    stale = client.post(
        f"{position_url}/reactivate",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == "POSITION_VERSION_CONFLICT"

    reactivated = client.post(
        f"{position_url}/reactivate",
        headers=normal_user_token_headers,
        json={"version": 2},
    )
    assert reactivated.status_code == 200, reactivated.text
    assert reactivated.json()["is_active"] is True
    assert reactivated.json()["version"] == 3

    corrected = client.post(
        f"{position_url}/code",
        headers=normal_user_token_headers,
        json={"code": "POS-CORRECTED", "version": 3},
    )
    assert corrected.status_code == 200, corrected.text

    stale_delete = client.request(
        "DELETE",
        position_url,
        headers=normal_user_token_headers,
        json={"version": 3},
    )
    assert stale_delete.status_code == 409, stale_delete.text
    assert stale_delete.json()["detail"]["code"] == "POSITION_VERSION_CONFLICT"

    deleted = client.request(
        "DELETE",
        position_url,
        headers=normal_user_token_headers,
        json={"version": 4},
    )
    assert deleted.status_code == 204, deleted.text
    assert (
        client.get(position_url, headers=normal_user_token_headers).status_code == 404
    )

    for historical_code in ["POS-STATUS", "POS-CORRECTED"]:
        lookup = client.get(
            f"{POSITIONS_URL}resolve/",
            headers=normal_user_token_headers,
            params={"company_id": company_id, "code": historical_code},
        )
        assert lookup.status_code == 404, lookup.text
        reused = create_position(
            client, normal_user_token_headers, company_id, historical_code.lower()
        )
        assert reused.status_code == 409, reused.text
        assert reused.json()["detail"]["code"] == "POSITION_CODE_CONFLICT"
