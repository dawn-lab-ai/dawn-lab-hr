import uuid

from fastapi.testclient import TestClient

from app.core.config import settings
from tests.api.routes.departments.test_departments import (
    DEPARTMENTS_URL,
    create_company,
    create_department,
)

COMPANIES_URL = f"{settings.API_V1_STR}/administrative/companies/"


def test_read_resolve_and_edit_only_name_and_sort_order(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    created = create_department(
        client,
        normal_user_token_headers,
        company_id,
        "\u2003Cafe\u0301  01\u00a0",
    ).json()
    department_url = f"{DEPARTMENTS_URL}{created['id']}"

    detail = client.get(department_url, headers=normal_user_token_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json() == created

    resolved = client.get(
        f"{DEPARTMENTS_URL}resolve/",
        headers=normal_user_token_headers,
        params={"company_id": company_id, "code": "CAFÉ  01"},
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json() == created

    edited_response = client.patch(
        department_url,
        headers=normal_user_token_headers,
        json={"name": "平台研发部", "sort_order": -5, "version": 1},
    )
    assert edited_response.status_code == 200, edited_response.text
    edited = edited_response.json()
    assert edited == {
        **created,
        "name": "平台研发部",
        "sort_order": -5,
        "version": 2,
    }

    stale = client.patch(
        department_url,
        headers=normal_user_token_headers,
        json={"name": "过期修改", "sort_order": 99, "version": 1},
    )
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == ("ADMIN_ORG_DEPARTMENT_VERSION_CONFLICT")
    assert (
        client.get(department_url, headers=normal_user_token_headers).json() == edited
    )


def test_ordinary_edit_forbids_company_parent_code_status_and_extra_fields(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    created = create_department(
        client, normal_user_token_headers, str(company["id"]), "FIXED"
    ).json()
    department_url = f"{DEPARTMENTS_URL}{created['id']}"

    for field, value in [
        ("company_id", str(uuid.uuid7())),
        ("parent_id", str(uuid.uuid7())),
        ("code", "CHANGED"),
        ("is_active", False),
        ("unexpected", True),
    ]:
        response = client.patch(
            department_url,
            headers=normal_user_token_headers,
            json={"name": "新名称", "sort_order": 0, "version": 1, field: value},
        )
        assert response.status_code == 422, (field, response.text)
        assert (
            client.get(department_url, headers=normal_user_token_headers).json()
            == created
        )


def test_code_correction_keeps_history_scoped_to_company_without_aliases(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    first_company = create_company(client, normal_user_token_headers, "COMPANY-A")
    second_company = create_company(client, normal_user_token_headers, "COMPANY-B")
    first_company_id = str(first_company["id"])
    second_company_id = str(second_company["id"])
    first = create_department(
        client,
        normal_user_token_headers,
        first_company_id,
        "\u2003Cafe\u0301  01\u00a0",
    ).json()
    second = create_department(
        client,
        normal_user_token_headers,
        second_company_id,
        "CAFÉ  01",
    )
    assert second.status_code == 201, second.text

    equivalent = client.post(
        f"{DEPARTMENTS_URL}{first['id']}/code",
        headers=normal_user_token_headers,
        json={"code": "CAFÉ  01", "version": 1},
    )
    assert equivalent.status_code == 200, equivalent.text
    assert equivalent.json()["code"] == "CAFÉ  01"
    assert equivalent.json()["version"] == 2

    stale = client.post(
        f"{DEPARTMENTS_URL}{first['id']}/code",
        headers=normal_user_token_headers,
        json={"code": "STALE-OVERWRITE", "version": 1},
    )
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == ("ADMIN_ORG_DEPARTMENT_VERSION_CONFLICT")

    corrected = client.post(
        f"{DEPARTMENTS_URL}{first['id']}/code",
        headers=normal_user_token_headers,
        json={"code": "SHARED-01", "version": 2},
    )
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()["id"] == first["id"]
    assert corrected.json()["version"] == 3

    old_lookup = client.get(
        f"{DEPARTMENTS_URL}resolve/",
        headers=normal_user_token_headers,
        params={"company_id": first_company_id, "code": "cafe\u0301  01"},
    )
    assert old_lookup.status_code == 404, old_lookup.text
    assert old_lookup.json()["detail"]["code"] == "ADMIN_ORG_DEPARTMENT_NOT_FOUND"
    current_lookup = client.get(
        f"{DEPARTMENTS_URL}resolve/",
        headers=normal_user_token_headers,
        params={"company_id": first_company_id, "code": "shared-01"},
    )
    assert current_lookup.status_code == 200, current_lookup.text
    assert current_lookup.json() == corrected.json()

    reused = create_department(
        client, normal_user_token_headers, first_company_id, "cafe\u0301  01"
    )
    assert reused.status_code == 409, reused.text
    assert reused.json()["detail"]["code"] == "ADMIN_ORG_DEPARTMENT_CODE_CONFLICT"

    same_code_other_company = client.post(
        f"{DEPARTMENTS_URL}{second.json()['id']}/code",
        headers=normal_user_token_headers,
        json={"code": "shared-01", "version": 1},
    )
    assert same_code_other_company.status_code == 200, same_code_other_company.text


def test_code_conflict_and_lookup_do_not_cross_company_boundaries(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    first_company = create_company(client, normal_user_token_headers, "CODE-A")
    second_company = create_company(client, normal_user_token_headers, "CODE-B")
    first_company_id = str(first_company["id"])
    second_company_id = str(second_company["id"])
    first = create_department(
        client, normal_user_token_headers, first_company_id, "Café-TAKEN"
    ).json()
    other = create_department(
        client, normal_user_token_headers, first_company_id, "AVAILABLE"
    ).json()

    conflict = client.post(
        f"{DEPARTMENTS_URL}{other['id']}/code",
        headers=normal_user_token_headers,
        json={"code": "cafe\u0301-taken", "version": 1},
    )
    assert conflict.status_code == 409, conflict.text
    assert conflict.json()["detail"]["code"] == "ADMIN_ORG_DEPARTMENT_CODE_CONFLICT"
    assert "duplicate key" not in conflict.text

    wrong_company_lookup = client.get(
        f"{DEPARTMENTS_URL}resolve/",
        headers=normal_user_token_headers,
        params={"company_id": second_company_id, "code": "Café-TAKEN"},
    )
    assert wrong_company_lookup.status_code == 404, wrong_company_lookup.text
    assert wrong_company_lookup.json()["detail"]["code"] == (
        "ADMIN_ORG_DEPARTMENT_NOT_FOUND"
    )
    assert (
        client.get(
            f"{DEPARTMENTS_URL}{first['id']}", headers=normal_user_token_headers
        ).json()
        == first
    )


def test_department_code_and_command_validation(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    for code in ["\u2003\u00a0", 123]:
        response = create_department(
            client, normal_user_token_headers, company_id, code
        )
        assert response.status_code == 422, response.text

    missing_company = create_department(
        client, normal_user_token_headers, str(uuid.uuid7()), "ORPHAN"
    )
    assert missing_company.status_code == 404, missing_company.text
    assert missing_company.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_NOT_FOUND"

    missing_parent = create_department(
        client,
        normal_user_token_headers,
        company_id,
        "PARENT-MISSING",
        parent_id=str(uuid.uuid7()),
    )
    assert missing_parent.status_code == 404, missing_parent.text
    assert missing_parent.json()["detail"]["code"] == (
        "ADMIN_ORG_DEPARTMENT_PARENT_NOT_FOUND"
    )

    missing_department = client.get(
        f"{DEPARTMENTS_URL}{uuid.uuid7()}", headers=normal_user_token_headers
    )
    assert missing_department.status_code == 404, missing_department.text
    assert missing_department.json()["detail"]["code"] == (
        "ADMIN_ORG_DEPARTMENT_NOT_FOUND"
    )
