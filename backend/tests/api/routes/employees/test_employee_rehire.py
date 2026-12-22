import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from httpx import Response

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
    COMPANIES_URL,
    POSITIONS_URL,
    create_company,
)


def rehire_employee(
    client: TestClient,
    headers: dict[str, str],
    employee: dict[str, object],
    assignment: tuple[dict[str, object], dict[str, object], dict[str, object]],
    **overrides: object,
) -> Response:
    company, department, position = assignment
    payload: dict[str, object] = {
        "status": "probation",
        "hire_date": "2026-03-01",
        "company_id": str(company["id"]),
        "department_id": str(department["id"]),
        "position_id": str(position["id"]),
        "supervisor_id": None,
        "cost_assignment": "unassigned",
        "cost_center_id": None,
        "version": employee["version"],
    }
    payload.update(overrides)
    return client.post(
        f"{EMPLOYEES_URL}{employee['id']}/rehire", headers=headers, json=payload
    )


def terminated_employee_with_cost(
    client: TestClient,
    headers: dict[str, str],
    *,
    company_code: str,
    cost_company_code: str,
    cost_center_code: str,
    code: str,
) -> tuple[
    tuple[dict[str, object], dict[str, object], dict[str, object]],
    dict[str, object],
    dict[str, object],
    dict[str, object],
]:
    assignment = create_administrative_assignment(
        client, headers, company_code=company_code
    )
    cost_company = create_company(client, headers, cost_company_code)
    cost_center = create_cost_center(
        client,
        headers,
        str(cost_company["id"]),
        cost_center_code,
    ).json()
    employee = onboard_employee(
        client,
        headers,
        assignment,
        code=code,
        status="active",
        hire_date="2026-01-01",
        cost_center_id=cost_center["id"],
    ).json()
    termination = terminate_employee(
        client,
        headers,
        employee,
        termination_date="2026-02-03",
    )
    assert termination.status_code == 200, termination.text
    return assignment, cost_company, cost_center, termination.json()


def current_employee(
    client: TestClient, headers: dict[str, str], employee: dict[str, object]
) -> dict[str, object]:
    response = client.get(f"{EMPLOYEES_URL}{employee['id']}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_cross_company_rehire_confirms_new_current_values_and_preserves_identity(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    _, _, _, employee = terminated_employee_with_cost(
        client,
        headers,
        company_code="REHIRE-CROSS-SOURCE",
        cost_company_code="REHIRE-CROSS-COST-COMPANY",
        cost_center_code="REHIRE-CROSS-OLD-COST",
        code="REHIRE-CROSS-EMPLOYEE",
    )
    target = create_administrative_assignment(
        client, headers, company_code="REHIRE-CROSS-TARGET"
    )
    target_company, _, _ = target
    target_supervisor = onboard_employee(
        client,
        headers,
        target,
        code="REHIRE-CROSS-SUPERVISOR",
        status="active",
    ).json()
    new_cost_center = create_cost_center(
        client,
        headers,
        str(target_company["id"]),
        "REHIRE-CROSS-NEW-COST",
    ).json()

    response = rehire_employee(
        client,
        headers,
        employee,
        target,
        status="active",
        supervisor_id=target_supervisor["id"],
        cost_assignment="change",
        cost_center_id=new_cost_center["id"],
    )

    assert response.status_code == 200, response.text
    rehired = response.json()
    assert rehired["id"] == employee["id"]
    assert rehired["code"] == employee["code"]
    assert rehired["name"] == employee["name"]
    assert rehired["gender"] == employee["gender"]
    assert rehired["status"] == "active"
    assert rehired["hire_date"] == "2026-03-01"
    assert rehired["termination_date"] is None
    assert rehired["company"] == target_company
    assert rehired["department"] == target[1]
    assert rehired["position"] == target[2]
    assert rehired["supervisor"]["id"] == target_supervisor["id"]
    assert rehired["cost_center"]["id"] == new_cost_center["id"]
    assert rehired["version"] == employee["version"] + 1
    assert current_employee(client, headers, employee) == rehired

    # The rehired employee counts as working again and may take direct reports.
    new_report = onboard_employee(
        client,
        headers,
        target,
        code="REHIRE-CROSS-REPORT",
        supervisor_id=employee["id"],
    )
    assert new_report.status_code == 201, new_report.text
    assert new_report.json()["supervisor"]["id"] == employee["id"]


def test_rehire_into_any_company_keeps_internal_identity_and_code(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    source, _, _, employee = terminated_employee_with_cost(
        client,
        headers,
        company_code="REHIRE-SAME-SOURCE",
        cost_company_code="REHIRE-SAME-COST-COMPANY",
        cost_center_code="REHIRE-SAME-COST",
        code="REHIRE-SAME-EMPLOYEE",
    )

    # Any group company includes the previous administrative company itself.
    response = rehire_employee(client, headers, employee, source)

    assert response.status_code == 200, response.text
    rehired = response.json()
    assert rehired["id"] == employee["id"]
    assert rehired["code"] == employee["code"]
    assert rehired["company"] == source[0]
    assert rehired["hire_date"] == "2026-03-01"
    assert rehired["termination_date"] is None


@pytest.mark.parametrize("current_status", ["probation", "active"])
def test_only_terminated_employee_can_be_rehired(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    current_status: str,
) -> None:
    headers = normal_user_token_headers
    assignment = create_administrative_assignment(
        client, headers, company_code=f"REHIRE-{current_status.upper()}-GUARD"
    )
    employee = onboard_employee(
        client,
        headers,
        assignment,
        code=f"REHIRE-{current_status.upper()}-EMPLOYEE",
        status=current_status,
        hire_date="2026-01-01",
    ).json()
    before = current_employee(client, headers, employee)

    response = rehire_employee(client, headers, employee, assignment)

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_NOT_TERMINATED"
    assert current_employee(client, headers, employee) == before


def test_rehire_request_requires_explicit_complete_confirmation(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    _, _, _, employee = terminated_employee_with_cost(
        client,
        headers,
        company_code="REHIRE-CONFIRM-SOURCE",
        cost_company_code="REHIRE-CONFIRM-COST-COMPANY",
        cost_center_code="REHIRE-CONFIRM-COST",
        code="REHIRE-CONFIRM-EMPLOYEE",
    )
    target = create_administrative_assignment(
        client, headers, company_code="REHIRE-CONFIRM-TARGET"
    )
    before = current_employee(client, headers, employee)

    invalid_overrides = [
        {"status": "terminated"},
        {"cost_assignment": "unallocated"},
        {"cost_assignment": "change"},
        {"cost_assignment": "change", "cost_center_id": None},
        {"cost_assignment": "keep", "cost_center_id": str(uuid.uuid4())},
        {"cost_assignment": "unassigned", "cost_center_id": str(uuid.uuid4())},
        {"unexpected": True},
    ]
    for overrides in invalid_overrides:
        response = rehire_employee(client, headers, employee, target, **overrides)
        assert response.status_code == 422, (overrides, response.text)

    # A request that omits the cost choice entirely is malformed, never a
    # silent keep.
    company, department, position = target
    incomplete = client.post(
        f"{EMPLOYEES_URL}{employee['id']}/rehire",
        headers=headers,
        json={
            "status": "probation",
            "hire_date": "2026-03-01",
            "company_id": str(company["id"]),
            "department_id": str(department["id"]),
            "position_id": str(position["id"]),
            "supervisor_id": None,
            "version": employee["version"],
        },
    )
    assert incomplete.status_code == 422, incomplete.text

    assert current_employee(client, headers, employee) == before


def test_rehire_hire_date_allows_the_termination_day_itself(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    source, _, _, employee = terminated_employee_with_cost(
        client,
        headers,
        company_code="REHIRE-DATE-SOURCE",
        cost_company_code="REHIRE-DATE-COST-COMPANY",
        cost_center_code="REHIRE-DATE-COST",
        code="REHIRE-DATE-EMPLOYEE",
    )

    same_day = rehire_employee(
        client, headers, employee, source, hire_date="2026-02-03"
    )

    assert same_day.status_code == 200, same_day.text
    assert same_day.json()["hire_date"] == "2026-02-03"
    assert same_day.json()["termination_date"] is None


def test_rehire_hire_date_rejects_earlier_than_termination(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    source, _, _, employee = terminated_employee_with_cost(
        client,
        headers,
        company_code="REHIRE-EARLY-SOURCE",
        cost_company_code="REHIRE-EARLY-COST-COMPANY",
        cost_center_code="REHIRE-EARLY-COST",
        code="REHIRE-EARLY-EMPLOYEE",
    )
    before = current_employee(client, headers, employee)

    response = rehire_employee(
        client, headers, employee, source, hire_date="2026-02-02"
    )

    assert response.status_code == 409, response.text
    assert (
        response.json()["detail"]["code"] == "EMPLOYEE_REHIRE_DATE_BEFORE_TERMINATION"
    )
    assert current_employee(client, headers, employee) == before


def test_rehire_hire_date_rejects_future_processing_date(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    source, _, _, employee = terminated_employee_with_cost(
        client,
        headers,
        company_code="REHIRE-FUTURE-SOURCE",
        cost_company_code="REHIRE-FUTURE-COST-COMPANY",
        cost_center_code="REHIRE-FUTURE-COST",
        code="REHIRE-FUTURE-EMPLOYEE",
    )
    before = current_employee(client, headers, employee)
    future = (datetime.now(UTC).date() + timedelta(days=1)).isoformat()

    response = rehire_employee(client, headers, employee, source, hire_date=future)

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_HIRE_DATE_IN_FUTURE"
    assert current_employee(client, headers, employee) == before


def test_rehire_cost_choices_cover_keep_unassigned_and_change(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    # The default termination date is today, so the same-day rehire date is
    # the earliest allowed confirmation date for these employees.
    processing_date = datetime.now(UTC).date().isoformat()
    target = create_administrative_assignment(
        client, headers, company_code="REHIRE-COST-TARGET"
    )
    cost_company = create_company(client, headers, "REHIRE-COST-COMPANY")
    kept_center = create_cost_center(
        client, headers, str(cost_company["id"]), "REHIRE-COST-KEPT"
    ).json()
    alternative_center = create_cost_center(
        client,
        headers,
        str(cost_company["id"]),
        "REHIRE-COST-ALTERNATIVE",
    ).json()

    source_employees: list[dict[str, object]] = []
    for index, code in enumerate(
        [
            "REHIRE-COST-KEEP-EMPLOYEE",
            "REHIRE-COST-UNASSIGNED-EMPLOYEE",
            "REHIRE-COST-CHANGE-EMPLOYEE",
        ]
    ):
        assignment = create_administrative_assignment(
            client, headers, company_code=f"REHIRE-COST-SOURCE-{index}"
        )
        onboarded = onboard_employee(
            client,
            headers,
            assignment,
            code=code,
            status="active",
            cost_center_id=kept_center["id"],
        )
        assert onboarded.status_code == 201, onboarded.text
        terminated = terminate_employee(client, headers, onboarded.json())
        assert terminated.status_code == 200, terminated.text
        source_employees.append(terminated.json())

    kept = rehire_employee(
        client,
        headers,
        source_employees[0],
        target,
        cost_assignment="keep",
        hire_date=processing_date,
    )
    assert kept.status_code == 200, kept.text
    assert kept.json()["cost_center"]["id"] == kept_center["id"]
    assert kept.json()["cost_center"]["company_id"] == cost_company["id"]
    assert kept.json()["cost_center"]["is_active"] is True

    unassigned = rehire_employee(
        client,
        headers,
        source_employees[1],
        target,
        cost_assignment="unassigned",
        hire_date=processing_date,
    )
    assert unassigned.status_code == 200, unassigned.text
    assert unassigned.json()["cost_center"] is None

    changed = rehire_employee(
        client,
        headers,
        source_employees[2],
        target,
        cost_assignment="change",
        cost_center_id=alternative_center["id"],
        hire_date=processing_date,
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["cost_center"]["id"] == alternative_center["id"]


def test_rehire_rejects_kept_deactivated_cost_center(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    _, _, cost_center, employee = terminated_employee_with_cost(
        client,
        headers,
        company_code="REHIRE-DEACTIVATED-SOURCE",
        cost_company_code="REHIRE-DEACTIVATED-COST-COMPANY",
        cost_center_code="REHIRE-DEACTIVATED-COST",
        code="REHIRE-DEACTIVATED-EMPLOYEE",
    )
    target = create_administrative_assignment(
        client, headers, company_code="REHIRE-DEACTIVATED-TARGET"
    )
    deactivated = client.post(
        f"{COST_CENTERS_URL}{cost_center['id']}/deactivate",
        headers=headers,
        json={"version": cost_center["version"]},
    )
    assert deactivated.status_code == 200, deactivated.text
    before = current_employee(client, headers, employee)

    response = rehire_employee(
        client, headers, employee, target, cost_assignment="keep"
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_COST_CENTER_INACTIVE"
    assert current_employee(client, headers, employee) == before

    # An explicit unassignment is still available for the same request.
    unassigned = rehire_employee(
        client, headers, employee, target, cost_assignment="unassigned"
    )
    assert unassigned.status_code == 200, unassigned.text
    assert unassigned.json()["cost_center"] is None


def test_rehire_rejects_kept_cost_center_of_deactivated_company(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    _, cost_company, _, employee = terminated_employee_with_cost(
        client,
        headers,
        company_code="REHIRE-COSTCO-SOURCE",
        cost_company_code="REHIRE-COSTCO-COST-COMPANY",
        cost_center_code="REHIRE-COSTCO-COST",
        code="REHIRE-COSTCO-EMPLOYEE",
    )
    target = create_administrative_assignment(
        client, headers, company_code="REHIRE-COSTCO-TARGET"
    )
    deactivated = client.post(
        f"{COMPANIES_URL}{cost_company['id']}/deactivate",
        headers=headers,
        json={"version": cost_company["version"]},
    )
    assert deactivated.status_code == 200, deactivated.text
    before = current_employee(client, headers, employee)

    response = rehire_employee(
        client, headers, employee, target, cost_assignment="keep"
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_INACTIVE"
    assert current_employee(client, headers, employee) == before

    unassigned = rehire_employee(
        client, headers, employee, target, cost_assignment="unassigned"
    )
    assert unassigned.status_code == 200, unassigned.text
    assert unassigned.json()["cost_center"] is None


def test_rehire_rejects_unavailable_administrative_targets(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    _, _, _, employee = terminated_employee_with_cost(
        client,
        headers,
        company_code="REHIRE-TARGET-SOURCE",
        cost_company_code="REHIRE-TARGET-COST-COMPANY",
        cost_center_code="REHIRE-TARGET-COST",
        code="REHIRE-TARGET-EMPLOYEE",
    )
    target = create_administrative_assignment(
        client, headers, company_code="REHIRE-TARGET-TARGET"
    )
    other = create_administrative_assignment(
        client, headers, company_code="REHIRE-TARGET-OTHER"
    )
    before = current_employee(client, headers, employee)

    department_mismatch = rehire_employee(
        client,
        headers,
        employee,
        target,
        department_id=other[1]["id"],
    )
    assert department_mismatch.status_code == 409, department_mismatch.text
    assert (
        department_mismatch.json()["detail"]["code"]
        == "EMPLOYEE_ADMINISTRATIVE_COMPANY_MISMATCH"
    )

    position_mismatch = rehire_employee(
        client,
        headers,
        employee,
        target,
        position_id=other[2]["id"],
    )
    assert position_mismatch.status_code == 409, position_mismatch.text
    assert (
        position_mismatch.json()["detail"]["code"]
        == "EMPLOYEE_ADMINISTRATIVE_COMPANY_MISMATCH"
    )

    target_company, target_department, target_position = target
    department_deactivated = client.post(
        f"{DEPARTMENTS_URL}{target_department['id']}/deactivate",
        headers=headers,
        json={"version": target_department["version"]},
    )
    assert department_deactivated.status_code == 200, department_deactivated.text
    department_inactive = rehire_employee(client, headers, employee, target)
    assert department_inactive.status_code == 409, department_inactive.text
    assert (
        department_inactive.json()["detail"]["code"] == "EMPLOYEE_DEPARTMENT_INACTIVE"
    )
    department_reactivated = client.post(
        f"{DEPARTMENTS_URL}{target_department['id']}/reactivate",
        headers=headers,
        json={"version": target_department["version"] + 1},
    )
    assert department_reactivated.status_code == 200, department_reactivated.text

    position_deactivated = client.post(
        f"{POSITIONS_URL}{target_position['id']}/deactivate",
        headers=headers,
        json={"version": target_position["version"]},
    )
    assert position_deactivated.status_code == 200, position_deactivated.text
    position_inactive = rehire_employee(client, headers, employee, target)
    assert position_inactive.status_code == 409, position_inactive.text
    assert position_inactive.json()["detail"]["code"] == "EMPLOYEE_POSITION_INACTIVE"
    position_reactivated = client.post(
        f"{POSITIONS_URL}{target_position['id']}/reactivate",
        headers=headers,
        json={"version": target_position["version"] + 1},
    )
    assert position_reactivated.status_code == 200, position_reactivated.text

    company_deactivated = client.post(
        f"{COMPANIES_URL}{target_company['id']}/deactivate",
        headers=headers,
        json={"version": target_company["version"]},
    )
    assert company_deactivated.status_code == 200, company_deactivated.text
    company_inactive = rehire_employee(client, headers, employee, target)
    assert company_inactive.status_code == 409, company_inactive.text
    assert company_inactive.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_INACTIVE"

    assert current_employee(client, headers, employee) == before


def test_rehire_validates_current_supervisor_qualifications(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    _, _, _, employee = terminated_employee_with_cost(
        client,
        headers,
        company_code="REHIRE-SUPER-SOURCE",
        cost_company_code="REHIRE-SUPER-COST-COMPANY",
        cost_center_code="REHIRE-SUPER-COST",
        code="REHIRE-SUPER-EMPLOYEE",
    )
    target = create_administrative_assignment(
        client, headers, company_code="REHIRE-SUPER-TARGET"
    )
    other = create_administrative_assignment(
        client, headers, company_code="REHIRE-SUPER-OTHER"
    )
    foreign_supervisor = onboard_employee(
        client,
        headers,
        other,
        code="REHIRE-SUPER-FOREIGN",
        status="active",
    ).json()
    terminated_candidate = onboard_employee(
        client,
        headers,
        target,
        code="REHIRE-SUPER-TERMINATED",
        status="active",
    ).json()
    terminated = terminate_employee(client, headers, terminated_candidate)
    assert terminated.status_code == 200, terminated.text
    before = current_employee(client, headers, employee)

    foreign = rehire_employee(
        client,
        headers,
        employee,
        target,
        supervisor_id=foreign_supervisor["id"],
    )
    assert foreign.status_code == 409, foreign.text
    assert foreign.json()["detail"]["code"] == "EMPLOYEE_SUPERVISOR_COMPANY_MISMATCH"

    not_working = rehire_employee(
        client,
        headers,
        employee,
        target,
        supervisor_id=terminated_candidate["id"],
    )
    assert not_working.status_code == 409, not_working.text
    assert not_working.json()["detail"]["code"] == "EMPLOYEE_SUPERVISOR_NOT_WORKING"

    self_reference = rehire_employee(
        client,
        headers,
        employee,
        target,
        supervisor_id=employee["id"],
    )
    assert self_reference.status_code == 409, self_reference.text
    assert self_reference.json()["detail"]["code"] == "EMPLOYEE_SUPERVISOR_CYCLE"

    missing = rehire_employee(
        client,
        headers,
        employee,
        target,
        supervisor_id=str(uuid.uuid4()),
    )
    assert missing.status_code == 404, missing.text
    assert missing.json()["detail"]["code"] == "EMPLOYEE_SUPERVISOR_NOT_FOUND"

    assert current_employee(client, headers, employee) == before


def test_failed_rehire_preserves_complete_termination_snapshot(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    source, cost_company, cost_center, employee = terminated_employee_with_cost(
        client,
        headers,
        company_code="REHIRE-SNAPSHOT-SOURCE",
        cost_company_code="REHIRE-SNAPSHOT-COST-COMPANY",
        cost_center_code="REHIRE-SNAPSHOT-COST",
        code="REHIRE-SNAPSHOT-EMPLOYEE",
    )
    target = create_administrative_assignment(
        client, headers, company_code="REHIRE-SNAPSHOT-TARGET"
    )
    before = current_employee(client, headers, employee)
    assert before["status"] == "terminated"
    assert before["termination_date"] == "2026-02-03"
    assert before["cost_center"]["id"] == cost_center["id"]

    rejected = rehire_employee(
        client, headers, employee, target, hire_date="2026-01-15"
    )
    assert rejected.status_code == 409, rejected.text

    stale = rehire_employee(
        client,
        headers,
        employee,
        target,
        version=employee["version"] + 5,
    )
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"

    missing = rehire_employee(
        client,
        headers,
        {**employee, "id": str(uuid.uuid4())},
        target,
    )
    assert missing.status_code == 404, missing.text
    assert missing.json()["detail"]["code"] == "EMPLOYEE_NOT_FOUND"

    assert current_employee(client, headers, employee) == before
    assert current_employee(client, headers, employee)["company"] == source[0]
    assert current_employee(client, headers, employee)["cost_center"] is not None
    assert (
        current_employee(client, headers, employee)["cost_center"]["company_id"]
        == cost_company["id"]
    )


def test_rehire_keeps_code_permanently_occupied(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    source, _, _, employee = terminated_employee_with_cost(
        client,
        headers,
        company_code="REHIRE-CODE-SOURCE",
        cost_company_code="REHIRE-CODE-COST-COMPANY",
        cost_center_code="REHIRE-CODE-COST",
        code="REHIRE-CODE-EMPLOYEE",
    )

    rehired = rehire_employee(client, headers, employee, source)
    assert rehired.status_code == 200, rehired.text
    assert rehired.json()["code"] == "REHIRE-CODE-EMPLOYEE"

    duplicate = onboard_employee(
        client,
        headers,
        create_administrative_assignment(
            client, headers, company_code="REHIRE-CODE-NEW"
        ),
        code="rehire-code-employee",
    )
    assert duplicate.status_code == 409, duplicate.text
    assert duplicate.json()["detail"]["code"] == "EMPLOYEE_CODE_CONFLICT"
