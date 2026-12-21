from datetime import UTC, datetime

from fastapi.testclient import TestClient

from tests.api.routes.employees.test_employee_termination import terminate_employee
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import create_company


def correct_employee_code(
    client: TestClient,
    headers: dict[str, str],
    employee: dict[str, object],
    code: object,
    **overrides: object,
) -> object:
    payload: dict[str, object] = {
        "code": code,
        "version": employee["version"],
    }
    payload.update(overrides)
    return client.post(
        f"{EMPLOYEES_URL}{employee['id']}/correct-code",
        headers=headers,
        json=payload,
    )


def test_code_correction_keeps_identity_and_assignments_in_every_state(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="CODE-FIX-ALL"
    )
    company, department, position = assignment
    supervisor = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CODE-FIX-ALL-SUPERVISOR",
    ).json()
    for status in ("probation", "active", "terminated"):
        employee = onboard_employee(
            client,
            normal_user_token_headers,
            assignment,
            code=f"CODE-FIX-ALL-{status.upper()}",
            status="probation" if status == "probation" else "active",
            supervisor_id=supervisor["id"],
        ).json()
        if status == "terminated":
            terminated = terminate_employee(
                client, normal_user_token_headers, employee
            )
            assert terminated.status_code == 200, terminated.text
            employee = terminated.json()

        response = correct_employee_code(
            client, normal_user_token_headers, employee, f"{status}-fixed-01"
        )

        assert response.status_code == 200, response.text
        corrected = response.json()
        # The internal identity, lifecycle state, and every current assignment
        # survive an employee code correction untouched.
        assert corrected["id"] == employee["id"]
        assert corrected["code"] == f"{status}-fixed-01"
        assert corrected["name"] == employee["name"]
        assert corrected["status"] == status
        assert corrected["hire_date"] == employee["hire_date"]
        assert corrected["termination_date"] == employee["termination_date"]
        assert corrected["company"] == company
        assert corrected["department"] == department
        assert corrected["position"] == position
        assert corrected["supervisor"] == employee["supervisor"]
        assert corrected["version"] == employee["version"] + 1
        current = client.get(
            f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
        )
        assert current.status_code == 200, current.text
        assert current.json() == corrected


def test_corrected_old_code_stays_reserved_and_stops_resolving(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="CODE-FIX-RESERVE"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CODE-FIX-RESERVE-EMPLOYEE",
    ).json()

    response = correct_employee_code(
        client,
        normal_user_token_headers,
        employee,
        "CODE-FIX-RESERVE-RENAMED",
    )

    assert response.status_code == 200, response.text
    assert response.json()["code"] == "CODE-FIX-RESERVE-RENAMED"

    # The previous key stays permanently occupied group-wide.
    reuse = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CODE-FIX-RESERVE-EMPLOYEE",
    )
    assert reuse.status_code == 409, reuse.text
    assert reuse.json()["detail"]["code"] == "EMPLOYEE_CODE_CONFLICT"

    # The reservation also wins over any later attempt to correct back.
    rollback = correct_employee_code(
        client,
        normal_user_token_headers,
        response.json(),
        "CODE-FIX-RESERVE-EMPLOYEE",
    )
    assert rollback.status_code == 409, rollback.text
    assert rollback.json()["detail"]["code"] == "EMPLOYEE_CODE_CONFLICT"


def test_case_only_and_canonically_equivalent_changes_allocate_nothing(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="CODE-FIX-FOLD"
    )
    # Onboarding stores the NFC-composed display form.
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CODE-FIX-FOLD-EMPLOYE\u0301",
    ).json()
    assert employee["code"] == "CODE-FIX-FOLD-EMPLOY\u00c9"

    response = correct_employee_code(
        client, normal_user_token_headers, employee, "code-fix-fold-employ\u00e9"
    )

    assert response.status_code == 200, response.text
    lowered = response.json()
    assert lowered["code"] == "code-fix-fold-employ\u00e9"

    # Resubmitting the canonically decomposed form recomposes to the current
    # code and reuses the existing comparison key without a new occupation.
    decomposed = correct_employee_code(
        client, normal_user_token_headers, lowered, "code-fix-fold-employe\u0301"
    )
    assert decomposed.status_code == 200, decomposed.text
    assert decomposed.json()["code"] == "code-fix-fold-employ\u00e9"


def test_casefold_equivalent_sharp_s_reuses_the_same_occupation(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="CODE-FIX-SHARP-S"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CODE-FIX-SHARP-S-STRASSE",
    ).json()

    # casefold maps the sharp s to ss, so both spellings share one key.
    response = correct_employee_code(
        client, normal_user_token_headers, employee, "code-fix-sharp-s-stra\u00dfe"
    )

    assert response.status_code == 200, response.text
    assert response.json()["code"] == "code-fix-sharp-s-stra\u00dfe"


def test_width_and_homoglyph_differences_are_new_occupations(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="CODE-FIX-WIDTH"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CODE-FIX-WIDTH-EMPLOYEE",
    ).json()

    response = correct_employee_code(
        client, normal_user_token_headers, employee, "CODE-FIX-WIDTH-ＥMPLOYEE"
    )

    assert response.status_code == 200, response.text
    assert response.json()["code"] == "CODE-FIX-WIDTH-ＥMPLOYEE"

    # The original ASCII key stays reserved for no one else.
    reuse = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CODE-FIX-WIDTH-EMPLOYEE",
    )
    assert reuse.status_code == 409, reuse.text


def test_correction_to_occupied_key_conflicts_without_side_effects(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="CODE-FIX-CLASH"
    )
    create_company(client, normal_user_token_headers, "CODE-FIX-CLASH-OTHER")
    onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CODE-FIX-CLASH-FIRST",
    )
    second = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CODE-FIX-CLASH-SECOND",
    ).json()

    response = correct_employee_code(
        client, normal_user_token_headers, second, "CODE-FIX-CLASH-FIRST"
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_CODE_CONFLICT"
    current = client.get(
        f"{EMPLOYEES_URL}{second['id']}", headers=normal_user_token_headers
    )
    assert current.status_code == 200, current.text
    assert current.json()["code"] == "CODE-FIX-CLASH-SECOND"
    assert current.json()["version"] == second["version"]


def test_correction_normalizes_surrounding_whitespace_only(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="CODE-FIX-SPACE"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CODE-FIX-SPACE-EMPLOYEE",
    ).json()

    response = correct_employee_code(
        client, normal_user_token_headers, employee, "  code-fix-space-employee  "
    )

    assert response.status_code == 200, response.text
    # Surrounding Unicode whitespace is trimmed; inner spacing stays literal.
    assert response.json()["code"] == "code-fix-space-employee"


def test_stale_version_returns_stable_conflict(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="CODE-FIX-VERSION"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CODE-FIX-VERSION-EMPLOYEE",
    ).json()

    response = correct_employee_code(
        client,
        normal_user_token_headers,
        employee,
        "CODE-FIX-VERSION-NEW",
        version=employee["version"] + 5,
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    )
    assert current.json()["code"] == "CODE-FIX-VERSION-EMPLOYEE"


def test_code_correction_after_termination_keeps_frozen_snapshot_dates(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="CODE-FIX-FROZEN"
    )
    today = datetime.now(UTC).date().isoformat()
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="CODE-FIX-FROZEN-EMPLOYEE",
        status="active",
        hire_date="2026-02-03",
    ).json()
    terminated = client.post(
        f"{EMPLOYEES_URL}{employee['id']}/terminate",
        headers=normal_user_token_headers,
        json={"termination_date": today, "version": employee["version"]},
    )
    assert terminated.status_code == 200, terminated.text

    response = correct_employee_code(
        client, normal_user_token_headers, terminated.json(), "CODE-FIX-FROZEN-NEW"
    )

    assert response.status_code == 200, response.text
    corrected = response.json()
    assert corrected["code"] == "CODE-FIX-FROZEN-NEW"
    assert corrected["status"] == "terminated"
    assert corrected["hire_date"] == "2026-02-03"
    assert corrected["termination_date"] == today
    assert corrected["company"] == employee["company"]
    assert corrected["department"] == employee["department"]
    assert corrected["position"] == employee["position"]
