import uuid

from fastapi.testclient import TestClient

from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_cost_center,
)
from tests.api.routes.departments.test_departments import DEPARTMENTS_URL
from tests.api.routes.employees.test_employee_termination import terminate_employee
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import (
    POSITIONS_URL,
    create_company,
)


def correct_employee_snapshot(
    client: TestClient,
    headers: dict[str, str],
    employee: dict[str, object],
    **overrides: object,
) -> object:
    payload: dict[str, object] = {"version": employee["version"]}
    payload.update(overrides)
    return client.post(
        f"{EMPLOYEES_URL}{employee['id']}/correct-snapshot",
        headers=headers,
        json=payload,
    )


def build_terminated_snapshot(
    client: TestClient,
    headers: dict[str, str],
    *,
    company_code: str,
    with_cost_center: bool = False,
    with_supervisor: bool = False,
) -> dict[str, object]:
    assignment = create_administrative_assignment(
        client, headers, company_code=company_code
    )
    payload_overrides: dict[str, object] = {"status": "active"}
    if with_supervisor:
        supervisor = onboard_employee(
            client,
            headers,
            assignment,
            code=f"{company_code}-SUPERVISOR",
        ).json()
        payload_overrides["supervisor_id"] = supervisor["id"]
    if with_cost_center:
        cost_company = create_company(client, headers, f"{company_code}-COST-CO")
        cost_center = create_cost_center(
            client, headers, str(cost_company["id"]), f"{company_code}-COST"
        ).json()
        payload_overrides["cost_center_id"] = cost_center["id"]
    employee = onboard_employee(
        client,
        headers,
        assignment,
        code=f"{company_code}-EMPLOYEE",
        **payload_overrides,
    ).json()
    terminated = terminate_employee(client, headers, employee)
    assert terminated.status_code == 200, terminated.text
    return terminated.json()


def test_snapshot_administrative_trio_moves_to_another_company(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    snapshot = build_terminated_snapshot(
        client,
        normal_user_token_headers,
        company_code="SNAP-MOVE",
        with_cost_center=True,
    )
    target_company = create_company(
        client, normal_user_token_headers, "SNAP-MOVE-TARGET"
    )
    target_department = client.post(
        DEPARTMENTS_URL,
        headers=normal_user_token_headers,
        json={
            "code": "SNAP-MOVE-TARGET-DEPT",
            "name": "目标部门",
            "company_id": target_company["id"],
        },
    ).json()
    target_position = client.post(
        POSITIONS_URL,
        headers=normal_user_token_headers,
        json={
            "code": "SNAP-MOVE-TARGET-POS",
            "name": "目标职位",
            "company_id": target_company["id"],
        },
    ).json()

    response = correct_employee_snapshot(
        client,
        normal_user_token_headers,
        snapshot,
        company_id=target_company["id"],
        department_id=target_department["id"],
        position_id=target_position["id"],
    )

    assert response.status_code == 200, response.text
    corrected = response.json()
    assert corrected["company"]["id"] == target_company["id"]
    assert corrected["department"]["id"] == target_department["id"]
    assert corrected["position"]["id"] == target_position["id"]
    # The frozen dates, cost assignment, and lifecycle state stay untouched.
    assert corrected["status"] == "terminated"
    assert corrected["hire_date"] == snapshot["hire_date"]
    assert corrected["termination_date"] == snapshot["termination_date"]
    assert corrected["cost_center"] == snapshot["cost_center"]
    assert corrected["version"] == snapshot["version"] + 1
    current = client.get(
        f"{EMPLOYEES_URL}{snapshot['id']}", headers=normal_user_token_headers
    )
    assert current.json() == corrected


def test_company_change_requires_the_full_trio(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    snapshot = build_terminated_snapshot(
        client, normal_user_token_headers, company_code="SNAP-TRIO"
    )
    target_company = create_company(
        client, normal_user_token_headers, "SNAP-TRIO-TARGET"
    )

    response = correct_employee_snapshot(
        client, normal_user_token_headers, snapshot, company_id=target_company["id"]
    )

    assert response.status_code == 409, response.text
    assert (
        response.json()["detail"]["code"] == "EMPLOYEE_ADMINISTRATIVE_COMPANY_MISMATCH"
    )


def test_changed_department_and_position_must_belong_to_the_company(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    snapshot = build_terminated_snapshot(
        client, normal_user_token_headers, company_code="SNAP-MATCH"
    )
    other_company = create_company(
        client, normal_user_token_headers, "SNAP-MATCH-OTHER"
    )
    foreign_department = client.post(
        DEPARTMENTS_URL,
        headers=normal_user_token_headers,
        json={
            "code": "SNAP-MATCH-FOREIGN-DEPT",
            "name": "外部部门",
            "company_id": other_company["id"],
        },
    ).json()
    foreign_position = client.post(
        POSITIONS_URL,
        headers=normal_user_token_headers,
        json={
            "code": "SNAP-MATCH-FOREIGN-POS",
            "name": "外部职位",
            "company_id": other_company["id"],
        },
    ).json()

    department_response = correct_employee_snapshot(
        client,
        normal_user_token_headers,
        snapshot,
        department_id=foreign_department["id"],
    )
    position_response = correct_employee_snapshot(
        client,
        normal_user_token_headers,
        snapshot,
        position_id=foreign_position["id"],
    )

    assert department_response.status_code == 409, department_response.text
    assert (
        department_response.json()["detail"]["code"]
        == "EMPLOYEE_ADMINISTRATIVE_COMPANY_MISMATCH"
    )
    assert position_response.status_code == 409, position_response.text
    assert (
        position_response.json()["detail"]["code"]
        == "EMPLOYEE_ADMINISTRATIVE_COMPANY_MISMATCH"
    )


def test_new_snapshot_targets_must_be_currently_available(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    snapshot = build_terminated_snapshot(
        client, normal_user_token_headers, company_code="SNAP-ACTIVE"
    )
    target_company = create_company(
        client, normal_user_token_headers, "SNAP-ACTIVE-TARGET"
    )
    department = client.post(
        DEPARTMENTS_URL,
        headers=normal_user_token_headers,
        json={
            "code": "SNAP-ACTIVE-DEPT",
            "name": "目标部门",
            "company_id": target_company["id"],
        },
    ).json()
    position = client.post(
        POSITIONS_URL,
        headers=normal_user_token_headers,
        json={
            "code": "SNAP-ACTIVE-POS",
            "name": "目标职位",
            "company_id": target_company["id"],
        },
    ).json()
    client.post(
        f"{DEPARTMENTS_URL}{department['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    client.post(
        f"{POSITIONS_URL}{position['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 1},
    )

    company_payload = {
        "company_id": target_company["id"],
        "department_id": department["id"],
        "position_id": position["id"],
        "version": snapshot["version"],
    }
    inactive_company = target_company
    client.post(
        f"/api/v1/administrative/companies/{inactive_company['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    company_response = client.post(
        f"{EMPLOYEES_URL}{snapshot['id']}/correct-snapshot",
        headers=normal_user_token_headers,
        json=company_payload,
    )
    assert company_response.status_code == 409, company_response.text
    assert company_response.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_INACTIVE"

    client.post(
        f"/api/v1/administrative/companies/{inactive_company['id']}/reactivate",
        headers=normal_user_token_headers,
        json={"version": 2},
    )
    department_response = client.post(
        f"{EMPLOYEES_URL}{snapshot['id']}/correct-snapshot",
        headers=normal_user_token_headers,
        json=company_payload,
    )
    assert department_response.status_code == 409, department_response.text
    assert (
        department_response.json()["detail"]["code"] == "EMPLOYEE_DEPARTMENT_INACTIVE"
    )

    client.post(
        f"{DEPARTMENTS_URL}{department['id']}/reactivate",
        headers=normal_user_token_headers,
        json={"version": 2},
    )
    position_response = client.post(
        f"{EMPLOYEES_URL}{snapshot['id']}/correct-snapshot",
        headers=normal_user_token_headers,
        json=company_payload,
    )
    assert position_response.status_code == 409, position_response.text
    assert position_response.json()["detail"]["code"] == "EMPLOYEE_POSITION_INACTIVE"


def test_unchanged_inactive_references_survive_snapshot_correction(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    snapshot = build_terminated_snapshot(
        client,
        normal_user_token_headers,
        company_code="SNAP-KEEP",
        with_cost_center=True,
        with_supervisor=True,
    )
    department_id = snapshot["department"]["id"]
    deactivated_department = client.post(
        f"{DEPARTMENTS_URL}{department_id}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert deactivated_department.status_code == 200, deactivated_department.text

    # Only the supervisor changes; the kept inactive department stays as-is.
    replacement = onboard_employee(
        client,
        normal_user_token_headers,
        create_administrative_assignment(
            client, normal_user_token_headers, company_code="SNAP-KEEP-REPLACEMENT"
        ),
        code="SNAP-KEEP-REPLACEMENT-EMPLOYEE",
    ).json()
    response = correct_employee_snapshot(
        client,
        normal_user_token_headers,
        snapshot,
        supervisor_id=replacement["id"],
    )

    assert response.status_code == 200, response.text
    corrected = response.json()
    assert corrected["department"]["id"] == department_id
    assert corrected["department"]["is_active"] is False
    assert corrected["supervisor"]["id"] == replacement["id"]


def test_cost_correction_accepts_cross_company_centers_and_unassigned(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    snapshot = build_terminated_snapshot(
        client,
        normal_user_token_headers,
        company_code="SNAP-COST",
        with_cost_center=True,
    )
    other_cost_company = create_company(
        client, normal_user_token_headers, "SNAP-COST-OTHER-CO"
    )
    other_center = create_cost_center(
        client, normal_user_token_headers, str(other_cost_company["id"]), "SNAP-COST-B"
    ).json()

    cross_response = correct_employee_snapshot(
        client, normal_user_token_headers, snapshot, cost_center_id=other_center["id"]
    )
    assert cross_response.status_code == 200, cross_response.text
    assert cross_response.json()["cost_center"]["id"] == other_center["id"]

    unassigned_response = correct_employee_snapshot(
        client,
        normal_user_token_headers,
        cross_response.json(),
        cost_center_id=None,
    )
    assert unassigned_response.status_code == 200, unassigned_response.text
    assert unassigned_response.json()["cost_center"] is None


def test_new_cost_target_and_its_company_must_be_available(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    snapshot = build_terminated_snapshot(
        client, normal_user_token_headers, company_code="SNAP-COST-ACTIVE"
    )
    cost_company = create_company(
        client, normal_user_token_headers, "SNAP-COST-ACTIVE-CO"
    )
    cost_center = create_cost_center(
        client, normal_user_token_headers, str(cost_company["id"]), "SNAP-COST-ACTIVE-C"
    ).json()

    client.post(
        f"{COST_CENTERS_URL}{cost_center['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    inactive_center_response = correct_employee_snapshot(
        client, normal_user_token_headers, snapshot, cost_center_id=cost_center["id"]
    )
    assert inactive_center_response.status_code == 409, inactive_center_response.text
    assert (
        inactive_center_response.json()["detail"]["code"]
        == "EMPLOYEE_COST_CENTER_INACTIVE"
    )

    client.post(
        f"{COST_CENTERS_URL}{cost_center['id']}/reactivate",
        headers=normal_user_token_headers,
        json={"version": 2},
    )
    client.post(
        f"/api/v1/administrative/companies/{cost_company['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    inactive_company_response = correct_employee_snapshot(
        client, normal_user_token_headers, snapshot, cost_center_id=cost_center["id"]
    )
    assert inactive_company_response.status_code == 409, inactive_company_response.text
    assert (
        inactive_company_response.json()["detail"]["code"]
        == "ADMIN_ORG_COMPANY_INACTIVE"
    )


def test_snapshot_supervisor_follows_the_restore_fact_exception(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    snapshot = build_terminated_snapshot(
        client, normal_user_token_headers, company_code="SNAP-FACT"
    )
    # A terminated employee of another company is a valid snapshot supervisor.
    foreign_snapshot = build_terminated_snapshot(
        client,
        normal_user_token_headers,
        company_code="SNAP-FACT-FOREIGN",
    )

    terminated_response = correct_employee_snapshot(
        client,
        normal_user_token_headers,
        snapshot,
        supervisor_id=foreign_snapshot["id"],
    )
    assert terminated_response.status_code == 200, terminated_response.text
    assert terminated_response.json()["supervisor"]["id"] == foreign_snapshot["id"]
    assert terminated_response.json()["supervisor"]["status"] == "terminated"

    vacant_response = correct_employee_snapshot(
        client,
        normal_user_token_headers,
        terminated_response.json(),
        supervisor_id=None,
    )
    assert vacant_response.status_code == 200, vacant_response.text
    assert vacant_response.json()["supervisor"] is None

    self_response = correct_employee_snapshot(
        client,
        normal_user_token_headers,
        vacant_response.json(),
        supervisor_id=snapshot["id"],
    )
    assert self_response.status_code == 409, self_response.text
    assert self_response.json()["detail"]["code"] == "EMPLOYEE_SUPERVISOR_CYCLE"

    missing_response = correct_employee_snapshot(
        client,
        normal_user_token_headers,
        vacant_response.json(),
        supervisor_id=str(uuid.uuid4()),
    )
    assert missing_response.status_code == 404, missing_response.text
    assert missing_response.json()["detail"]["code"] == "EMPLOYEE_SUPERVISOR_NOT_FOUND"


def test_two_terminated_snapshots_may_point_at_each_other(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    first = build_terminated_snapshot(
        client, normal_user_token_headers, company_code="SNAP-MUTUAL-A"
    )
    second = build_terminated_snapshot(
        client, normal_user_token_headers, company_code="SNAP-MUTUAL-B"
    )

    forward = correct_employee_snapshot(
        client, normal_user_token_headers, first, supervisor_id=second["id"]
    )
    backward = correct_employee_snapshot(
        client, normal_user_token_headers, second, supervisor_id=first["id"]
    )

    assert forward.status_code == 200, forward.text
    assert backward.status_code == 200, backward.text
    assert forward.json()["supervisor"]["id"] == second["id"]
    assert backward.json()["supervisor"]["id"] == first["id"]


def test_snapshot_supervisor_does_not_join_the_current_reporting_graph(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    snapshot = build_terminated_snapshot(
        client, normal_user_token_headers, company_code="SNAP-GRAPH"
    )
    working_assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="SNAP-GRAPH-WORKING"
    )
    working = onboard_employee(
        client,
        normal_user_token_headers,
        working_assignment,
        code="SNAP-GRAPH-WORKING-EMPLOYEE",
    ).json()

    response = correct_employee_snapshot(
        client, normal_user_token_headers, snapshot, supervisor_id=working["id"]
    )
    assert response.status_code == 200, response.text

    # The frozen edge is invisible to current-graph checks: the working
    # employee still terminates without any handover complaint.
    termination = terminate_employee(client, normal_user_token_headers, working)
    assert termination.status_code == 200, termination.text


def test_inbound_snapshot_reference_still_blocks_physical_deletion(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    snapshot = build_terminated_snapshot(
        client, normal_user_token_headers, company_code="SNAP-PROTECT"
    )
    target_assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="SNAP-PROTECT-TARGET"
    )
    target = onboard_employee(
        client,
        normal_user_token_headers,
        target_assignment,
        code="SNAP-PROTECT-TARGET-EMPLOYEE",
    ).json()
    response = correct_employee_snapshot(
        client, normal_user_token_headers, snapshot, supervisor_id=target["id"]
    )
    assert response.status_code == 200, response.text

    deletion = client.request(
        "DELETE",
        f"{EMPLOYEES_URL}{target['id']}",
        headers=normal_user_token_headers,
        json={"version": target["version"]},
    )

    assert deletion.status_code == 409, deletion.text
    assert deletion.json()["detail"]["code"] == "EMPLOYEE_DELETE_PROTECTED"
    current = client.get(
        f"{EMPLOYEES_URL}{target['id']}", headers=normal_user_token_headers
    )
    assert current.status_code == 200, current.text


def test_snapshot_correction_rejects_a_working_employee(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="SNAP-WORKING"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="SNAP-WORKING-EMPLOYEE",
    ).json()

    response = correct_employee_snapshot(
        client, normal_user_token_headers, employee, supervisor_id=None
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_SNAPSHOT_NOT_TERMINATED"
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    )
    assert current.json()["version"] == employee["version"]


def test_snapshot_correction_cannot_clear_required_attribution(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    snapshot = build_terminated_snapshot(
        client, normal_user_token_headers, company_code="SNAP-REQUIRED"
    )

    for field in ("company_id", "department_id", "position_id"):
        response = client.post(
            f"{EMPLOYEES_URL}{snapshot['id']}/correct-snapshot",
            headers=normal_user_token_headers,
            json={field: None, "version": snapshot["version"]},
        )
        assert response.status_code == 422, response.text

    current = client.get(
        f"{EMPLOYEES_URL}{snapshot['id']}", headers=normal_user_token_headers
    )
    assert current.json() == snapshot


def test_empty_snapshot_correction_is_rejected(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    snapshot = build_terminated_snapshot(
        client, normal_user_token_headers, company_code="SNAP-EMPTY"
    )

    response = client.post(
        f"{EMPLOYEES_URL}{snapshot['id']}/correct-snapshot",
        headers=normal_user_token_headers,
        json={"version": snapshot["version"]},
    )

    assert response.status_code == 422, response.text
    current = client.get(
        f"{EMPLOYEES_URL}{snapshot['id']}", headers=normal_user_token_headers
    )
    assert current.json()["version"] == snapshot["version"]


def test_stale_version_returns_stable_conflict(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    snapshot = build_terminated_snapshot(
        client,
        normal_user_token_headers,
        company_code="SNAP-VERSION",
        with_supervisor=True,
    )

    response = correct_employee_snapshot(
        client, normal_user_token_headers, snapshot, supervisor_id=None
    )
    assert response.status_code == 200, response.text

    stale = correct_employee_snapshot(
        client, normal_user_token_headers, snapshot, supervisor_id=None
    )
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
