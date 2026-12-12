from fastapi.testclient import TestClient

from app.core.config import settings
from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_company,
    create_cost_center,
)
from tests.api.routes.departments.test_departments import create_department


def test_create_rejects_cross_company_parent_without_reserving_code(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers, "CREATE-A")
    other_company = create_company(client, normal_user_token_headers, "CREATE-B")
    foreign_parent = create_cost_center(
        client, normal_user_token_headers, str(other_company["id"]), "FOREIGN"
    ).json()

    rejected = create_cost_center(
        client,
        normal_user_token_headers,
        str(company["id"]),
        "ROLLBACK-CODE",
        parent_id=foreign_parent["id"],
    )
    assert rejected.status_code == 409, rejected.text
    assert rejected.json()["detail"]["code"] == "COST_CENTER_COMPANY_MISMATCH"

    created = create_cost_center(
        client, normal_user_token_headers, str(company["id"]), "rollback-code"
    )
    assert created.status_code == 201, created.text


def test_unicode_comparison_keeps_distinct_business_codes_separate(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers, "UNICODE-CC")
    company_id = str(company["id"])
    created = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "\u2003Cafe\u0301  Global\u00a0",
    )
    assert created.status_code == 201, created.text
    assert created.json()["code"] == "Café  Global"

    duplicate = create_cost_center(
        client, normal_user_token_headers, company_id, "CAFÉ  GLOBAL"
    )
    assert duplicate.status_code == 409, duplicate.text
    assert duplicate.json()["detail"]["code"] == "COST_CENTER_CODE_CONFLICT"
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
        response = create_cost_center(
            client, normal_user_token_headers, company_id, code
        )
        assert response.status_code == 201, (code, response.text)
        assert response.json()["code"] == code

    lookup = client.get(
        f"{COST_CENTERS_URL}resolve/",
        headers=normal_user_token_headers,
        params={"company_id": company_id, "code": "full-a"},
    )
    assert lookup.status_code == 200, lookup.text
    assert lookup.json()["code"] == "FULL-A"


def test_move_does_not_modify_administrative_department_tree(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers, "INDEPENDENT")
    company_id = str(company["id"])
    department = create_department(
        client, normal_user_token_headers, company_id, "ADMIN-ROOT"
    ).json()
    root = create_cost_center(
        client, normal_user_token_headers, company_id, "COST-ROOT"
    ).json()
    child = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "COST-CHILD",
        parent_id=root["id"],
    ).json()
    target = create_cost_center(
        client, normal_user_token_headers, company_id, "COST-TARGET"
    ).json()

    moved = client.post(
        f"{COST_CENTERS_URL}{child['id']}/parent",
        headers=normal_user_token_headers,
        json={"parent_id": target["id"], "version": child["version"]},
    )
    assert moved.status_code == 200, moved.text

    department_url = (
        f"{settings.API_V1_STR}/administrative/departments/{department['id']}"
    )
    current_department = client.get(department_url, headers=normal_user_token_headers)
    assert current_department.status_code == 200, current_department.text
    assert current_department.json() == department
