"""Department physical deletion guards.

A department is only deletable without direct child departments and without
any employee current administrative or termination snapshot reference. Its
manager is an outbound reference and disappears with the node, so an
appointed manager never blocks deletion.
"""

from fastapi.testclient import TestClient

from app.core.config import settings
from tests.api.routes.departments.test_departments import (
    DEPARTMENTS_URL,
    create_company,
    create_department,
)
from tests.api.routes.employees.test_employee_termination import terminate_employee
from tests.api.routes.employees.test_employees import (
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import create_position


def _delete_department(
    client: TestClient, headers: dict[str, str], department: dict[str, object]
) -> object:
    return client.request(
        "DELETE",
        f"{DEPARTMENTS_URL}{department['id']}",
        headers=headers,
        json={"version": department["version"]},
    )


def test_leaf_department_without_references_can_be_deleted(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers, "DDEL-EMPTY")
    department = create_department(
        client, normal_user_token_headers, str(company["id"]), "DDEL-LEAF"
    ).json()

    deleted = _delete_department(client, normal_user_token_headers, department)

    assert deleted.status_code == 204, deleted.text
    assert (
        client.get(
            f"{DEPARTMENTS_URL}{department['id']}", headers=normal_user_token_headers
        ).status_code
        == 404
    )


def test_department_delete_is_blocked_by_current_employee_reference(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DDEL-CURRENT"
    )
    _, department, _ = assignment
    onboard_employee(client, normal_user_token_headers, assignment, code="EMP-DDEL")

    deleted = _delete_department(client, normal_user_token_headers, department)

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "ADMIN_ORG_DEPARTMENT_DELETE_PROTECTED"
    assert (
        client.get(
            f"{DEPARTMENTS_URL}{department['id']}", headers=normal_user_token_headers
        ).json()
        == department
    )


def test_department_delete_is_blocked_by_terminated_snapshot_reference(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DDEL-SNAPSHOT"
    )
    _, department, _ = assignment
    employee = onboard_employee(
        client, normal_user_token_headers, assignment, code="EMP-DDEL-SNAP"
    ).json()
    terminated = terminate_employee(client, normal_user_token_headers, employee)
    assert terminated.status_code == 200, terminated.text

    deleted = _delete_department(client, normal_user_token_headers, department)

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "ADMIN_ORG_DEPARTMENT_DELETE_PROTECTED"


def test_department_manager_outbound_reference_does_not_block_deletion(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers, "DDEL-MGR")
    company_id = str(company["id"])
    home = create_department(
        client, normal_user_token_headers, company_id, "DDEL-HOME"
    ).json()
    doomed = create_department(
        client, normal_user_token_headers, company_id, "DDEL-DOOMED"
    ).json()
    position = create_position(
        client, normal_user_token_headers, company_id, "POS-DDEL"
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        (company, home, position),
        code="EMP-DDEL-MGR",
    ).json()
    appointed = client.post(
        f"{DEPARTMENTS_URL}{doomed['id']}/manager",
        headers=normal_user_token_headers,
        json={"manager_id": str(employee["id"]), "version": doomed["version"]},
    )
    assert appointed.status_code == 200, appointed.text

    deleted = _delete_department(
        client, normal_user_token_headers, appointed.json()
    )

    assert deleted.status_code == 204, deleted.text
    # The manager link was an outbound reference of the deleted node.
    assert (
        client.get(
            f"{DEPARTMENTS_URL}{doomed['id']}", headers=normal_user_token_headers
        ).status_code
        == 404
    )
    current_employee = client.get(
        f"{settings.API_V1_STR}/employees/{employee['id']}",
        headers=normal_user_token_headers,
    )
    assert current_employee.status_code == 200, current_employee.text
    assert current_employee.json()["department"]["id"] == home["id"]


def test_department_code_stays_permanently_reserved_after_deletion(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers, "DDEL-CODE")
    department = create_department(
        client, normal_user_token_headers, str(company["id"]), "DDEL-RESERVED"
    ).json()
    deleted = _delete_department(client, normal_user_token_headers, department)
    assert deleted.status_code == 204, deleted.text

    lookup = client.get(
        f"{DEPARTMENTS_URL}resolve/",
        headers=normal_user_token_headers,
        params={"company_id": str(company["id"]), "code": "DDEL-RESERVED"},
    )
    assert lookup.status_code == 404, lookup.text

    reused = create_department(
        client, normal_user_token_headers, str(company["id"]), "ddel-reserved"
    )
    assert reused.status_code == 409, reused.text
    assert reused.json()["detail"]["code"] == "ADMIN_ORG_DEPARTMENT_CODE_CONFLICT"
