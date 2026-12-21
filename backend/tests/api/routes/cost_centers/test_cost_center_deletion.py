"""Cost center physical deletion guards.

A cost center is only deletable without direct children and without any
working employee current cost attribution or termination snapshot reference.
Cross-company references are equally protected, and the manager is an outbound
reference that disappears with the node.
"""

from fastapi.testclient import TestClient

from app.core.config import settings
from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_company,
    create_cost_center,
)
from tests.api.routes.departments.test_departments import create_department
from tests.api.routes.employees.test_employee_termination import terminate_employee
from tests.api.routes.employees.test_employees import (
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import create_position


def _delete_cost_center(
    client: TestClient, headers: dict[str, str], cost_center: dict[str, object]
) -> object:
    return client.request(
        "DELETE",
        f"{COST_CENTERS_URL}{cost_center['id']}",
        headers=headers,
        json={"version": cost_center["version"]},
    )


def test_leaf_cost_center_without_references_can_be_deleted(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers, "CDEL-EMPTY")
    cost_center = create_cost_center(
        client, normal_user_token_headers, str(company["id"]), "CDEL-LEAF"
    ).json()

    deleted = _delete_cost_center(client, normal_user_token_headers, cost_center)

    assert deleted.status_code == 204, deleted.text
    assert (
        client.get(
            f"{COST_CENTERS_URL}{cost_center['id']}",
            headers=normal_user_token_headers,
        ).status_code
        == 404
    )


def test_cost_center_delete_is_blocked_by_current_cost_reference(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers, "CDEL-CURRENT")
    company_id = str(company["id"])
    department = create_department(
        client, normal_user_token_headers, company_id, "DEPT-CDEL"
    ).json()
    position = create_position(
        client, normal_user_token_headers, company_id, "POS-CDEL"
    ).json()
    cost_center = create_cost_center(
        client, normal_user_token_headers, company_id, "CDEL-CC"
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        (company, department, position),
        code="EMP-CDEL",
        cost_center_id=str(cost_center["id"]),
    ).json()
    assert employee["cost_center"]["id"] == cost_center["id"]

    deleted = _delete_cost_center(client, normal_user_token_headers, cost_center)

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "COST_CENTER_DELETE_PROTECTED"
    assert (
        client.get(
            f"{COST_CENTERS_URL}{cost_center['id']}",
            headers=normal_user_token_headers,
        ).json()
        == cost_center
    )


def test_cost_center_delete_is_blocked_by_terminated_snapshot_cost_reference(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers, "CDEL-SNAPSHOT")
    company_id = str(company["id"])
    department = create_department(
        client, normal_user_token_headers, company_id, "DEPT-CDEL"
    ).json()
    position = create_position(
        client, normal_user_token_headers, company_id, "POS-CDEL"
    ).json()
    cost_center = create_cost_center(
        client, normal_user_token_headers, company_id, "CDEL-CC-SNAP"
    ).json()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        (company, department, position),
        code="EMP-CDEL-SNAP",
        cost_center_id=str(cost_center["id"]),
    ).json()
    terminated = terminate_employee(client, normal_user_token_headers, employee)
    assert terminated.status_code == 200, terminated.text

    deleted = _delete_cost_center(client, normal_user_token_headers, cost_center)

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "COST_CENTER_DELETE_PROTECTED"


def test_cross_company_cost_reference_blocks_deletion(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    home_assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="CDEL-HOME"
    )
    home_company, home_department, home_position = home_assignment
    foreign_company = create_company(client, normal_user_token_headers, "CDEL-FOREIGN")
    foreign_center = create_cost_center(
        client, normal_user_token_headers, str(foreign_company["id"]), "CDEL-FOREIGN-CC"
    ).json()
    onboard_employee(
        client,
        normal_user_token_headers,
        home_assignment,
        code="EMP-CDEL-XCC",
        cost_center_id=str(foreign_center["id"]),
    )

    deleted = _delete_cost_center(
        client, normal_user_token_headers, foreign_center
    )

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "COST_CENTER_DELETE_PROTECTED"
    # The home company and its administrative tree are unaffected.
    assert (
        client.get(
            f"{settings.API_V1_STR}/administrative/companies/{home_company['id']}",
            headers=normal_user_token_headers,
        ).json()["is_active"]
        is True
    )
    assert home_department["company_id"] == home_company["id"]
    assert home_position["company_id"] == home_company["id"]


def test_cost_center_manager_outbound_reference_does_not_block_deletion(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="CDEL-MGR"
    )
    company, department, position = assignment
    cost_center = create_cost_center(
        client, normal_user_token_headers, str(company["id"]), "CDEL-CC-MGR"
    ).json()
    manager = onboard_employee(
        client, normal_user_token_headers, assignment, code="EMP-CDEL-MGR"
    ).json()
    appointed = client.post(
        f"{COST_CENTERS_URL}{cost_center['id']}/manager",
        headers=normal_user_token_headers,
        json={"manager_id": str(manager["id"]), "version": cost_center["version"]},
    )
    assert appointed.status_code == 200, appointed.text

    deleted = _delete_cost_center(client, normal_user_token_headers, appointed.json())

    assert deleted.status_code == 204, deleted.text
    current_manager = client.get(
        f"{settings.API_V1_STR}/employees/{manager['id']}",
        headers=normal_user_token_headers,
    )
    assert current_manager.status_code == 200, current_manager.text
    assert current_manager.json()["department"]["id"] == department["id"]
    assert current_manager.json()["position"]["id"] == position["id"]


def test_cost_center_code_stays_permanently_reserved_after_deletion(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers, "CDEL-CODE")
    cost_center = create_cost_center(
        client, normal_user_token_headers, str(company["id"]), "CDEL-RESERVED"
    ).json()
    deleted = _delete_cost_center(client, normal_user_token_headers, cost_center)
    assert deleted.status_code == 204, deleted.text

    lookup = client.get(
        f"{COST_CENTERS_URL}resolve/",
        headers=normal_user_token_headers,
        params={"company_id": str(company["id"]), "code": "CDEL-RESERVED"},
    )
    assert lookup.status_code == 404, lookup.text

    reused = create_cost_center(
        client, normal_user_token_headers, str(company["id"]), "cdel-reserved"
    )
    assert reused.status_code == 409, reused.text
    assert reused.json()["detail"]["code"] == "COST_CENTER_CODE_CONFLICT"
