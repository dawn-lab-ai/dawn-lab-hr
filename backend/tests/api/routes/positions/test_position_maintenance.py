import uuid

from fastapi.testclient import TestClient

from app.core.config import settings
from tests.api.routes.positions.test_positions import (
    POSITIONS_URL,
    create_company,
    create_position,
)

COMPANIES_URL = f"{settings.API_V1_STR}/administrative/companies/"


def test_code_correction_keeps_history_scoped_to_company_without_aliases(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    first_company = create_company(client, normal_user_token_headers, "POS-COMPANY-A")
    second_company = create_company(client, normal_user_token_headers, "POS-COMPANY-B")
    first_company_id = str(first_company["id"])
    second_company_id = str(second_company["id"])
    first = create_position(
        client,
        normal_user_token_headers,
        first_company_id,
        "\u2003Cafe\u0301  01\u00a0",
    ).json()
    second = create_position(
        client,
        normal_user_token_headers,
        second_company_id,
        "CAFÉ  01",
    )
    assert second.status_code == 201, second.text

    equivalent = client.post(
        f"{POSITIONS_URL}{first['id']}/code",
        headers=normal_user_token_headers,
        json={"code": "CAFÉ  01", "version": 1},
    )
    assert equivalent.status_code == 200, equivalent.text
    assert equivalent.json()["id"] == first["id"]
    assert equivalent.json()["code"] == "CAFÉ  01"
    assert equivalent.json()["version"] == 2

    corrected = client.post(
        f"{POSITIONS_URL}{first['id']}/code",
        headers=normal_user_token_headers,
        json={"code": "SHARED-01", "version": 2},
    )
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()["id"] == first["id"]
    assert corrected.json()["company_id"] == first_company_id
    assert corrected.json()["version"] == 3

    old_lookup = client.get(
        f"{POSITIONS_URL}resolve/",
        headers=normal_user_token_headers,
        params={"company_id": first_company_id, "code": "cafe\u0301  01"},
    )
    assert old_lookup.status_code == 404, old_lookup.text
    assert old_lookup.json()["detail"]["code"] == "POSITION_NOT_FOUND"
    current_lookup = client.get(
        f"{POSITIONS_URL}resolve/",
        headers=normal_user_token_headers,
        params={"company_id": first_company_id, "code": "shared-01"},
    )
    assert current_lookup.status_code == 200, current_lookup.text
    assert current_lookup.json() == corrected.json()

    reused = create_position(
        client, normal_user_token_headers, first_company_id, "cafe\u0301  01"
    )
    assert reused.status_code == 409, reused.text
    assert reused.json()["detail"]["code"] == "POSITION_CODE_CONFLICT"

    same_code_other_company = client.post(
        f"{POSITIONS_URL}{second.json()['id']}/code",
        headers=normal_user_token_headers,
        json={"code": "shared-01", "version": 1},
    )
    assert same_code_other_company.status_code == 200, same_code_other_company.text


def test_ordinary_commands_reject_company_department_salary_and_unknown_fields(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    created = create_position(
        client, normal_user_token_headers, company_id, "FIXED-POSITION"
    ).json()
    position_url = f"{POSITIONS_URL}{created['id']}"

    for field, value in [
        ("company_id", str(uuid.uuid7())),
        ("code", "CHANGED"),
        ("is_active", False),
        ("default_department_id", str(uuid.uuid7())),
        ("applicable_department_ids", []),
        ("salary_scheme_id", str(uuid.uuid7())),
        ("unexpected", True),
    ]:
        response = client.patch(
            position_url,
            headers=normal_user_token_headers,
            json={"name": "新名称", "version": 1, field: value},
        )
        assert response.status_code == 422, (field, response.text)
        assert (
            client.get(position_url, headers=normal_user_token_headers).json()
            == created
        )

    for field, value in [
        ("default_department_id", str(uuid.uuid7())),
        ("applicable_department_ids", []),
        ("salary_scheme_id", str(uuid.uuid7())),
    ]:
        response = client.post(
            POSITIONS_URL,
            headers=normal_user_token_headers,
            json={
                "company_id": company_id,
                "code": "INVALID-SHAPE",
                "name": "非法职位",
                field: value,
            },
        )
        assert response.status_code == 422, (field, response.text)


def test_unicode_comparison_and_company_scoped_conflicts(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    first_company = create_company(client, normal_user_token_headers, "UNICODE-A")
    second_company = create_company(client, normal_user_token_headers, "UNICODE-B")
    first_company_id = str(first_company["id"])
    second_company_id = str(second_company["id"])
    created_response = create_position(
        client,
        normal_user_token_headers,
        first_company_id,
        "\u2003Cafe\u0301  Global\u00a0",
    )
    assert created_response.status_code == 201, created_response.text
    assert created_response.json()["code"] == "Café  Global"

    duplicate = create_position(
        client, normal_user_token_headers, first_company_id, "CAFÉ  GLOBAL"
    )
    assert duplicate.status_code == 409, duplicate.text
    assert duplicate.json() == {
        "detail": {
            "code": "POSITION_CODE_CONFLICT",
            "message": "Position code is already in use in this company",
        }
    }
    assert "duplicate key" not in duplicate.text

    for code in [
        "FULL-Ａ",
        "FULL-A",
        "FULL-Α",
        "ZERO\u200b-1",
        "ZERO-1",
        "SPACE 1",
        "SPACE  1",
    ]:
        response = create_position(
            client, normal_user_token_headers, first_company_id, code
        )
        assert response.status_code == 201, (code, response.text)
        assert response.json()["code"] == code

    other_company = create_position(
        client, normal_user_token_headers, second_company_id, "café  global"
    )
    assert other_company.status_code == 201, other_company.text
    wrong_company_lookup = client.get(
        f"{POSITIONS_URL}resolve/",
        headers=normal_user_token_headers,
        params={"company_id": second_company_id, "code": "FULL-A"},
    )
    assert wrong_company_lookup.status_code == 404, wrong_company_lookup.text
    assert wrong_company_lookup.json()["detail"]["code"] == "POSITION_NOT_FOUND"


def test_company_availability_and_input_validation(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    for code in ["\u2003\u00a0", 123]:
        response = create_position(client, normal_user_token_headers, company_id, code)
        assert response.status_code == 422, response.text

    missing_company = create_position(
        client, normal_user_token_headers, str(uuid.uuid7()), "ORPHAN"
    )
    assert missing_company.status_code == 404, missing_company.text
    assert missing_company.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_NOT_FOUND"

    deactivated = client.post(
        f"{COMPANIES_URL}{company_id}/deactivate",
        headers=normal_user_token_headers,
        json={"version": company["version"]},
    )
    assert deactivated.status_code == 200, deactivated.text
    blocked = create_position(
        client, normal_user_token_headers, company_id, "BLOCKED-COMPANY"
    )
    assert blocked.status_code == 409, blocked.text
    assert blocked.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_INACTIVE"

    reactivated = client.post(
        f"{COMPANIES_URL}{company_id}/reactivate",
        headers=normal_user_token_headers,
        json={"version": deactivated.json()["version"]},
    )
    assert reactivated.status_code == 200, reactivated.text
    accepted = create_position(
        client, normal_user_token_headers, company_id, "ACCEPTED-COMPANY"
    )
    assert accepted.status_code == 201, accepted.text

    missing_position = client.get(
        f"{POSITIONS_URL}{uuid.uuid7()}", headers=normal_user_token_headers
    )
    assert missing_position.status_code == 404, missing_position.text
    assert missing_position.json()["detail"]["code"] == "POSITION_NOT_FOUND"
