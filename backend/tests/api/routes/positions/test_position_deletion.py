"""Position physical deletion guards.

A position is only deletable without any employee current or termination
snapshot reference. Employees keep position_id as frozen snapshots, so a
terminated employee permanently protects the position.
"""

from fastapi.testclient import TestClient

from app.core.config import settings
from tests.api.routes.employees.test_employee_termination import terminate_employee
from tests.api.routes.employees.test_employees import (
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import (
    POSITIONS_URL,
    create_company,
    create_position,
)


def _delete_position(
    client: TestClient, headers: dict[str, str], position: dict[str, object]
) -> object:
    return client.request(
        "DELETE",
        f"{POSITIONS_URL}{position['id']}",
        headers=headers,
        json={"version": position["version"]},
    )


def test_position_delete_is_blocked_by_current_employee_reference(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="PDEL-CURRENT"
    )
    _, _, position = assignment
    onboard_employee(client, normal_user_token_headers, assignment, code="EMP-PDEL")

    deleted = _delete_position(client, normal_user_token_headers, position)

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "POSITION_DELETE_PROTECTED"
    assert (
        client.get(
            f"{POSITIONS_URL}{position['id']}", headers=normal_user_token_headers
        ).json()
        == position
    )


def test_position_delete_is_blocked_by_terminated_snapshot_reference(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="PDEL-SNAPSHOT"
    )
    _, _, position = assignment
    employee = onboard_employee(
        client, normal_user_token_headers, assignment, code="EMP-PDEL-SNAP"
    ).json()
    terminated = terminate_employee(client, normal_user_token_headers, employee)
    assert terminated.status_code == 200, terminated.text

    deleted = _delete_position(client, normal_user_token_headers, position)

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "POSITION_DELETE_PROTECTED"


def test_company_shared_position_needs_all_references_cleared_first(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="PDEL-SHARED"
    )
    _, department, position = assignment
    first = onboard_employee(
        client, normal_user_token_headers, assignment, code="EMP-PDEL-A"
    ).json()
    onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="EMP-PDEL-B",
        status="active",
    )
    # A single remaining reference is enough protection.
    first_delete = _delete_position(client, normal_user_token_headers, position)
    assert first_delete.status_code == 409, first_delete.text
    assert first_delete.json()["detail"]["code"] == "POSITION_DELETE_PROTECTED"

    terminated = terminate_employee(client, normal_user_token_headers, first)
    assert terminated.status_code == 200, terminated.text

    still_protected = _delete_position(client, normal_user_token_headers, position)
    assert still_protected.status_code == 409, still_protected.text
    assert still_protected.json()["detail"]["code"] == "POSITION_DELETE_PROTECTED"
