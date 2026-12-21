"""Company physical deletion guards.

A company is only deletable with no departments, positions, cost centers, and
no employee current administrative or termination snapshot references.
Deletion never cascades, never migrates, and never releases the historical
code.
"""

from fastapi.testclient import TestClient

from app.core.config import settings
from tests.api.routes.cost_centers.test_cost_centers import create_cost_center
from tests.api.routes.departments.test_departments import create_department
from tests.api.routes.employees.test_employee_termination import terminate_employee
from tests.api.routes.employees.test_employees import (
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import create_position

COMPANIES_URL = f"{settings.API_V1_STR}/administrative/companies/"


def _delete_company(
    client: TestClient, headers: dict[str, str], company: dict[str, object]
) -> object:
    return client.request(
        "DELETE",
        f"{COMPANIES_URL}{company['id']}",
        headers=headers,
        json={"version": company["version"]},
    )


def test_company_without_archives_can_be_deleted(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = client.post(
        COMPANIES_URL,
        headers=normal_user_token_headers,
        json={"code": "DEL-EMPTY", "name": "远川科技"},
    ).json()

    deleted = _delete_company(client, normal_user_token_headers, company)

    assert deleted.status_code == 204, deleted.text
    assert (
        client.get(
            f"{COMPANIES_URL}{company['id']}", headers=normal_user_token_headers
        ).status_code
        == 404
    )
    listing = client.get(COMPANIES_URL, headers=normal_user_token_headers)
    assert listing.status_code == 200, listing.text
    assert listing.json()["count"] == 0


def test_company_delete_is_blocked_by_department_reference(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = client.post(
        COMPANIES_URL,
        headers=normal_user_token_headers,
        json={"code": "DEL-DEPT", "name": "远川科技"},
    ).json()
    create_department(client, normal_user_token_headers, str(company["id"]), "DEPT-DEL")

    deleted = _delete_company(client, normal_user_token_headers, company)

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_DELETE_PROTECTED"
    assert (
        client.get(
            f"{COMPANIES_URL}{company['id']}", headers=normal_user_token_headers
        ).json()
        == company
    )


def test_company_delete_is_blocked_by_position_reference(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = client.post(
        COMPANIES_URL,
        headers=normal_user_token_headers,
        json={"code": "DEL-POS", "name": "远川科技"},
    ).json()
    create_position(client, normal_user_token_headers, str(company["id"]), "POS-DEL")

    deleted = _delete_company(client, normal_user_token_headers, company)

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_DELETE_PROTECTED"


def test_company_delete_is_blocked_by_cost_center_reference(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = client.post(
        COMPANIES_URL,
        headers=normal_user_token_headers,
        json={"code": "DEL-CC", "name": "远川科技"},
    ).json()
    create_cost_center(client, normal_user_token_headers, str(company["id"]), "CC-DEL")

    deleted = _delete_company(client, normal_user_token_headers, company)

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_DELETE_PROTECTED"


def test_company_delete_is_blocked_by_current_employee_reference(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DEL-EMP-CUR"
    )
    company, _, _ = assignment
    onboard_employee(client, normal_user_token_headers, assignment, code="EMP-BLOCK")

    deleted = _delete_company(client, normal_user_token_headers, company)

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_DELETE_PROTECTED"


def test_company_delete_is_blocked_by_terminated_snapshot_reference(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DEL-EMP-SNAP"
    )
    company, _, _ = assignment
    employee = onboard_employee(
        client, normal_user_token_headers, assignment, code="EMP-SNAP"
    ).json()
    terminated = terminate_employee(client, normal_user_token_headers, employee)
    assert terminated.status_code == 200, terminated.text

    deleted = _delete_company(client, normal_user_token_headers, company)

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_DELETE_PROTECTED"
    snapshot = client.get(
        f"{settings.API_V1_STR}/employees/{employee['id']}",
        headers=normal_user_token_headers,
    )
    assert snapshot.status_code == 200, snapshot.text
    assert snapshot.json()["status"] == "terminated"


def test_company_code_stays_permanently_reserved_after_deletion(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = client.post(
        COMPANIES_URL,
        headers=normal_user_token_headers,
        json={"code": "DEL-RESERVED", "name": "远川科技"},
    ).json()
    deleted = _delete_company(client, normal_user_token_headers, company)
    assert deleted.status_code == 204, deleted.text

    lookup = client.get(
        f"{COMPANIES_URL}resolve/",
        headers=normal_user_token_headers,
        params={"code": "DEL-RESERVED"},
    )
    assert lookup.status_code == 404, lookup.text

    reused = client.post(
        COMPANIES_URL,
        headers=normal_user_token_headers,
        json={"code": "del-reserved", "name": "远川科技"},
    )
    assert reused.status_code == 409, reused.text
    assert reused.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_CODE_CONFLICT"


def test_stale_company_delete_returns_conflict_and_preserves_company(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = client.post(
        COMPANIES_URL,
        headers=normal_user_token_headers,
        json={"code": "DEL-STALE", "name": "远川科技"},
    ).json()

    stale = _delete_company(
        client,
        normal_user_token_headers,
        {**company, "version": company["version"] + 5},
    )

    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_VERSION_CONFLICT"
    assert (
        client.get(
            f"{COMPANIES_URL}{company['id']}", headers=normal_user_token_headers
        ).json()
        == company
    )
