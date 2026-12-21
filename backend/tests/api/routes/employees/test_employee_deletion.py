"""Physical deletion of explicitly confirmed miscreated working employees.

Deletion is an exception, never a substitute for termination: terminated
employees are undeletable, every surviving inbound reference (current direct
report, frozen termination snapshot supervisor, department manager, cost
center manager) blocks deletion, codes stay permanently reserved, and the
employee's own outbound administrative and cost references disappear with the
row.
"""

import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient

from app.core.config import settings
from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_company as create_cost_center_company,
    create_cost_center,
)
from tests.api.routes.departments.test_departments import (
    DEPARTMENTS_URL,
    create_company,
    create_department,
)
from tests.api.routes.employees.test_employee_termination import terminate_employee
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import (
    POSITIONS_URL,
    create_position,
)


def test_miscreated_probation_employee_can_be_physically_deleted(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DEL-PROBATION"
    )
    company, department, position = assignment
    employee = onboard_employee(
        client, normal_user_token_headers, assignment, code="MIS-PROBATION"
    ).json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"

    deleted = client.request(
        "DELETE",
        employee_url,
        headers=normal_user_token_headers,
        json={"version": employee["version"]},
    )

    assert deleted.status_code == 204, deleted.text
    assert (
        client.get(employee_url, headers=normal_user_token_headers).status_code == 404
    )
    # The empty archives stay untouched: nothing is cascaded.
    assert (
        client.get(
            f"{DEPARTMENTS_URL}{department['id']}", headers=normal_user_token_headers
        ).json()
        == department
    )
    assert (
        client.get(
            f"{POSITIONS_URL}{position['id']}", headers=normal_user_token_headers
        ).json()
        == position
    )
    assert (
        client.get(
            f"{settings.API_V1_STR}/administrative/companies/{company['id']}",
            headers=normal_user_token_headers,
        ).json()
        == company
    )


def test_deleted_employee_code_stays_permanently_reserved(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DEL-RESERVED"
    )
    employee = onboard_employee(
        client, normal_user_token_headers, assignment, code="MIS-RESERVED"
    ).json()

    deleted = client.request(
        "DELETE",
        f"{EMPLOYEES_URL}{employee['id']}",
        headers=normal_user_token_headers,
        json={"version": employee["version"]},
    )
    assert deleted.status_code == 204, deleted.text

    reused = onboard_employee(
        client, normal_user_token_headers, assignment, code="mis-reserved"
    )
    assert reused.status_code == 409, reused.text
    assert reused.json()["detail"]["code"] == "EMPLOYEE_CODE_CONFLICT"


def test_active_employee_deletion_releases_outbound_cost_reference(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_cost_center_company(client, normal_user_token_headers, "DEL-OUT")
    company_id = str(company["id"])
    department = create_department(
        client, normal_user_token_headers, company_id, "DEPT-OUT"
    ).json()
    position = create_position(
        client, normal_user_token_headers, company_id, "POS-OUT"
    ).json()
    cost_center = create_cost_center(
        client, normal_user_token_headers, company_id, "CC-OUT"
    ).json()
    assignment = (company, department, position)
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MIS-OUT",
        status="active",
        cost_center_id=str(cost_center["id"]),
    ).json()

    deleted = client.request(
        "DELETE",
        f"{EMPLOYEES_URL}{employee['id']}",
        headers=normal_user_token_headers,
        json={"version": employee["version"]},
    )
    assert deleted.status_code == 204, deleted.text

    # The employee's own outbound cost reference disappeared with the row, so
    # the now unreferenced cost center is deletable again.
    released = client.request(
        "DELETE",
        f"{COST_CENTERS_URL}{cost_center['id']}",
        headers=normal_user_token_headers,
        json={"version": cost_center["version"]},
    )
    assert released.status_code == 204, released.text


def test_terminated_employee_can_never_be_physically_deleted(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DEL-TERMINATED"
    )
    employee = onboard_employee(
        client, normal_user_token_headers, assignment, code="MIS-TERM"
    ).json()
    terminated = terminate_employee(client, normal_user_token_headers, employee)
    assert terminated.status_code == 200, terminated.text
    terminated_employee = terminated.json()

    deleted = client.request(
        "DELETE",
        f"{EMPLOYEES_URL}{employee['id']}",
        headers=normal_user_token_headers,
        json={"version": terminated_employee["version"]},
    )

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "EMPLOYEE_DELETE_TERMINATED"
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    )
    assert current.status_code == 200, current.text
    assert current.json() == terminated_employee


def test_current_direct_report_blocks_deletion(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DEL-REPORT"
    )
    supervisor = onboard_employee(
        client, normal_user_token_headers, assignment, code="MIS-SUPER"
    ).json()
    onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MIS-REPORT",
        supervisor_id=str(supervisor["id"]),
    )

    deleted = client.request(
        "DELETE",
        f"{EMPLOYEES_URL}{supervisor['id']}",
        headers=normal_user_token_headers,
        json={"version": supervisor["version"]},
    )

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "EMPLOYEE_DELETE_PROTECTED"
    assert (
        client.get(
            f"{EMPLOYEES_URL}{supervisor['id']}", headers=normal_user_token_headers
        ).json()
        == supervisor
    )


def test_terminated_snapshot_supervisor_reference_still_blocks_deletion(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DEL-SNAPSHOT"
    )
    supervisor = onboard_employee(
        client, normal_user_token_headers, assignment, code="MIS-SUPER-SNAP"
    ).json()
    report = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MIS-REPORT-SNAP",
        supervisor_id=str(supervisor["id"]),
    ).json()
    terminated_report = terminate_employee(
        client, normal_user_token_headers, report
    ).json()
    assert terminated_report["status"] == "terminated"

    deleted = client.request(
        "DELETE",
        f"{EMPLOYEES_URL}{supervisor['id']}",
        headers=normal_user_token_headers,
        json={"version": supervisor["version"]},
    )

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "EMPLOYEE_DELETE_PROTECTED"


def test_department_manager_reference_blocks_deletion(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DEL-DEPTMGR"
    )
    _, department, _ = assignment
    manager = onboard_employee(
        client, normal_user_token_headers, assignment, code="MIS-DEPTMGR"
    ).json()
    appointed = client.post(
        f"{DEPARTMENTS_URL}{department['id']}/manager",
        headers=normal_user_token_headers,
        json={"manager_id": str(manager["id"]), "version": department["version"]},
    )
    assert appointed.status_code == 200, appointed.text

    deleted = client.request(
        "DELETE",
        f"{EMPLOYEES_URL}{manager['id']}",
        headers=normal_user_token_headers,
        json={"version": manager["version"]},
    )

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "EMPLOYEE_DELETE_PROTECTED"


def test_cost_center_manager_reference_blocks_deletion(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_cost_center_company(client, normal_user_token_headers, "DEL-CCMGR")
    company_id = str(company["id"])
    department = create_department(
        client, normal_user_token_headers, company_id, "DEPT-CCMGR"
    ).json()
    position = create_position(
        client, normal_user_token_headers, company_id, "POS-CCMGR"
    ).json()
    cost_center = create_cost_center(
        client, normal_user_token_headers, company_id, "CC-CCMGR"
    ).json()
    assignment = (company, department, position)
    manager = onboard_employee(
        client, normal_user_token_headers, assignment, code="MIS-CCMGR"
    ).json()
    appointed = client.post(
        f"{COST_CENTERS_URL}{cost_center['id']}/manager",
        headers=normal_user_token_headers,
        json={"manager_id": str(manager["id"]), "version": cost_center["version"]},
    )
    assert appointed.status_code == 200, appointed.text

    deleted = client.request(
        "DELETE",
        f"{EMPLOYEES_URL}{manager['id']}",
        headers=normal_user_token_headers,
        json={"version": manager["version"]},
    )

    assert deleted.status_code == 409, deleted.text
    assert deleted.json()["detail"]["code"] == "EMPLOYEE_DELETE_PROTECTED"


def test_explicit_handover_restores_deletion_eligibility(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DEL-HANDOVER"
    )
    supervisor = onboard_employee(
        client, normal_user_token_headers, assignment, code="MIS-OLD-SUPER"
    ).json()
    replacement = onboard_employee(
        client, normal_user_token_headers, assignment, code="MIS-NEW-SUPER"
    ).json()
    report = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="MIS-MOVED-REPORT",
        supervisor_id=str(supervisor["id"]),
    ).json()
    reassigned = client.patch(
        f"{EMPLOYEES_URL}{report['id']}",
        headers=normal_user_token_headers,
        json={"supervisor_id": str(replacement["id"]), "version": report["version"]},
    )
    assert reassigned.status_code == 200, reassigned.text

    deleted = client.request(
        "DELETE",
        f"{EMPLOYEES_URL}{supervisor['id']}",
        headers=normal_user_token_headers,
        json={"version": supervisor["version"]},
    )

    assert deleted.status_code == 204, deleted.text


def test_stale_version_returns_conflict_and_preserves_employee(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DEL-STALE"
    )
    employee = onboard_employee(
        client, normal_user_token_headers, assignment, code="MIS-STALE"
    ).json()

    stale = client.request(
        "DELETE",
        f"{EMPLOYEES_URL}{employee['id']}",
        headers=normal_user_token_headers,
        json={"version": employee["version"] + 100},
    )

    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    assert (
        client.get(
            f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
        ).json()
        == employee
    )


def test_unknown_employee_delete_returns_not_found(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    response = client.request(
        "DELETE",
        f"{EMPLOYEES_URL}{uuid.uuid4()}",
        headers=normal_user_token_headers,
        json={"version": 1},
    )

    assert response.status_code == 404, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_NOT_FOUND"


def test_delete_and_parallel_supervisor_assignment_race_closes_cleanly(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DEL-RACE"
    )
    doomed = onboard_employee(
        client, normal_user_token_headers, assignment, code="MIS-RACE"
    ).json()
    barrier = Barrier(2)

    def delete() -> object:
        barrier.wait()
        return client.request(
            "DELETE",
            f"{EMPLOYEES_URL}{doomed['id']}",
            headers=normal_user_token_headers,
            json={"version": doomed["version"]},
        )

    def onboard_reporter() -> object:
        barrier.wait()
        return onboard_employee(
            client,
            normal_user_token_headers,
            assignment,
            code="MIS-RACE-REPORT",
            supervisor_id=str(doomed["id"]),
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        delete_future = executor.submit(delete)
        onboard_future = executor.submit(onboard_reporter)
        deletion = delete_future.result()
        onboarding = onboard_future.result()

    if deletion.status_code == 204:
        # Both closed outcomes are legitimate: the onboarding read either saw
        # the deletion (missing supervisor) or lost the insert-time FK check.
        if onboarding.status_code == 404:
            assert onboarding.json()["detail"]["code"] == (
                "EMPLOYEE_SUPERVISOR_NOT_FOUND"
            )
        else:
            assert onboarding.status_code == 409, onboarding.text
            assert onboarding.json()["detail"]["code"] == (
                "EMPLOYEE_CONSTRAINT_CONFLICT"
            )
    else:
        assert deletion.status_code == 409, deletion.text
        assert deletion.json()["detail"]["code"] == "EMPLOYEE_DELETE_PROTECTED"
        assert onboarding.status_code == 201, onboarding.text
