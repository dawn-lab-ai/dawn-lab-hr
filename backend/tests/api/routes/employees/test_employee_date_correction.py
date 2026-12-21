from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from tests.api.routes.employees.test_employee_termination import terminate_employee
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)


def correct_employee_dates(
    client: TestClient,
    headers: dict[str, str],
    employee: dict[str, object],
    **overrides: object,
) -> object:
    payload: dict[str, object] = {"version": employee["version"]}
    payload.update(overrides)
    return client.post(
        f"{EMPLOYEES_URL}{employee['id']}/correct-dates",
        headers=headers,
        json=payload,
    )


def test_working_employee_hire_date_correction_keeps_termination_empty(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DATE-FIX-WORKING"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="DATE-FIX-WORKING-EMPLOYEE",
        hire_date="2026-01-01",
    ).json()

    response = correct_employee_dates(
        client, normal_user_token_headers, employee, hire_date="2026-01-05"
    )

    assert response.status_code == 200, response.text
    corrected = response.json()
    assert corrected["hire_date"] == "2026-01-05"
    assert corrected["termination_date"] is None
    assert corrected["status"] == "probation"
    assert corrected["version"] == employee["version"] + 1
    assert corrected["company"] == employee["company"]
    assert corrected["department"] == employee["department"]
    assert corrected["position"] == employee["position"]
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    )
    assert current.status_code == 200, current.text
    assert current.json() == corrected


def test_working_employee_cannot_introduce_a_termination_date(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DATE-FIX-LIFECYCLE"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="DATE-FIX-LIFECYCLE-EMPLOYEE",
        hire_date="2026-01-01",
    ).json()

    response = correct_employee_dates(
        client,
        normal_user_token_headers,
        employee,
        hire_date="2026-01-05",
        termination_date=datetime.now(UTC).date().isoformat(),
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_DATE_CORRECTION_INVALID"
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    )
    assert current.json()["hire_date"] == "2026-01-01"
    assert current.json()["termination_date"] is None
    assert current.json()["version"] == employee["version"]


def test_working_employee_cannot_submit_an_empty_termination_date(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DATE-FIX-EMPTY-TERM"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="DATE-FIX-EMPTY-TERM-EMPLOYEE",
        hire_date="2026-01-01",
    ).json()

    response = correct_employee_dates(
        client, normal_user_token_headers, employee, termination_date=None
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_DATE_CORRECTION_INVALID"


def test_empty_correction_is_rejected(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DATE-FIX-EMPTY"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="DATE-FIX-EMPTY-EMPLOYEE",
        hire_date="2026-01-01",
    ).json()

    response = correct_employee_dates(client, normal_user_token_headers, employee)

    assert response.status_code == 422, response.text
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    )
    assert current.json()["version"] == employee["version"]


def test_working_employee_hire_date_cannot_exceed_processing_date(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DATE-FIX-FUTURE-HIRE"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="DATE-FIX-FUTURE-HIRE-EMPLOYEE",
        hire_date="2026-01-01",
    ).json()
    tomorrow = (datetime.now(UTC).date() + timedelta(days=1)).isoformat()

    response = correct_employee_dates(
        client, normal_user_token_headers, employee, hire_date=tomorrow
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_HIRE_DATE_IN_FUTURE"


def test_terminated_employee_can_correct_both_dates_of_the_current_segment(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DATE-FIX-TERMINATED"
    )
    company, department, position = assignment
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="DATE-FIX-TERMINATED-EMPLOYEE",
        status="active",
        hire_date="2026-01-01",
    ).json()
    terminated = terminate_employee(
        client, normal_user_token_headers, employee, termination_date="2026-06-15"
    )
    assert terminated.status_code == 200, terminated.text

    response = correct_employee_dates(
        client,
        normal_user_token_headers,
        terminated.json(),
        hire_date="2026-02-01",
        termination_date="2026-05-20",
    )

    assert response.status_code == 200, response.text
    corrected = response.json()
    assert corrected["status"] == "terminated"
    assert corrected["hire_date"] == "2026-02-01"
    assert corrected["termination_date"] == "2026-05-20"
    assert corrected["company"] == company
    assert corrected["department"] == department
    assert corrected["position"] == position
    assert corrected["supervisor"] == terminated.json()["supervisor"]
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    )
    assert current.json() == corrected


def test_terminated_employee_correction_only_changes_submitted_fields(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DATE-FIX-PARTIAL"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="DATE-FIX-PARTIAL-EMPLOYEE",
        status="active",
        hire_date="2026-01-01",
    ).json()
    terminated = terminate_employee(
        client, normal_user_token_headers, employee, termination_date="2026-06-15"
    )
    assert terminated.status_code == 200, terminated.text

    response = correct_employee_dates(
        client, normal_user_token_headers, terminated.json(), hire_date="2026-02-01"
    )

    assert response.status_code == 200, response.text
    corrected = response.json()
    assert corrected["hire_date"] == "2026-02-01"
    assert corrected["termination_date"] == "2026-06-15"


def test_terminated_employee_cannot_clear_the_termination_date(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DATE-FIX-CLEAR-TERM"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="DATE-FIX-CLEAR-TERM-EMPLOYEE",
        status="active",
        hire_date="2026-01-01",
    ).json()
    terminated = terminate_employee(
        client, normal_user_token_headers, employee, termination_date="2026-06-15"
    )
    assert terminated.status_code == 200, terminated.text

    response = correct_employee_dates(
        client, normal_user_token_headers, terminated.json(), termination_date=None
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_DATE_CORRECTION_INVALID"
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    )
    assert current.json()["termination_date"] == "2026-06-15"
    assert current.json()["version"] == terminated.json()["version"]


def test_corrected_termination_date_cannot_precede_current_segment_hire(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DATE-FIX-ORDER"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="DATE-FIX-ORDER-EMPLOYEE",
        status="active",
        hire_date="2026-01-01",
    ).json()
    terminated = terminate_employee(
        client, normal_user_token_headers, employee, termination_date="2026-06-15"
    )
    assert terminated.status_code == 200, terminated.text

    response = correct_employee_dates(
        client,
        normal_user_token_headers,
        terminated.json(),
        termination_date="2025-12-31",
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_TERMINATION_DATE_BEFORE_HIRE"


def test_corrected_hire_date_cannot_follow_current_segment_termination(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DATE-FIX-HIRE-ORDER"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="DATE-FIX-HIRE-ORDER-EMPLOYEE",
        status="active",
        hire_date="2026-01-01",
    ).json()
    terminated = terminate_employee(
        client, normal_user_token_headers, employee, termination_date="2026-06-15"
    )
    assert terminated.status_code == 200, terminated.text

    response = correct_employee_dates(
        client, normal_user_token_headers, terminated.json(), hire_date="2026-07-01"
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_TERMINATION_DATE_BEFORE_HIRE"


def test_corrected_termination_date_cannot_exceed_processing_date(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DATE-FIX-FUTURE-TERM"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="DATE-FIX-FUTURE-TERM-EMPLOYEE",
        status="active",
        hire_date="2026-01-01",
    ).json()
    terminated = terminate_employee(
        client, normal_user_token_headers, employee, termination_date="2026-06-15"
    )
    assert terminated.status_code == 200, terminated.text
    tomorrow = (datetime.now(UTC).date() + timedelta(days=1)).isoformat()

    response = correct_employee_dates(
        client, normal_user_token_headers, terminated.json(), termination_date=tomorrow
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "EMPLOYEE_TERMINATION_DATE_IN_FUTURE"


def test_same_day_hire_and_termination_stay_valid(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DATE-FIX-SAME-DAY"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="DATE-FIX-SAME-DAY-EMPLOYEE",
        status="active",
        hire_date="2026-01-01",
    ).json()
    terminated = terminate_employee(
        client, normal_user_token_headers, employee, termination_date="2026-06-15"
    )
    assert terminated.status_code == 200, terminated.text

    response = correct_employee_dates(
        client,
        normal_user_token_headers,
        terminated.json(),
        hire_date="2026-05-20",
        termination_date="2026-05-20",
    )

    assert response.status_code == 200, response.text
    assert response.json()["hire_date"] == "2026-05-20"
    assert response.json()["termination_date"] == "2026-05-20"


def test_stale_version_returns_stable_conflict(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(
        client, normal_user_token_headers, company_code="DATE-FIX-VERSION"
    )
    employee = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        code="DATE-FIX-VERSION-EMPLOYEE",
        hire_date="2026-01-01",
    ).json()

    response = correct_employee_dates(
        client, normal_user_token_headers, employee, hire_date="2026-01-05"
    )
    assert response.status_code == 200, response.text

    stale = correct_employee_dates(
        client, normal_user_token_headers, employee, hire_date="2026-01-06"
    )

    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    current = client.get(
        f"{EMPLOYEES_URL}{employee['id']}", headers=normal_user_token_headers
    )
    assert current.json()["hire_date"] == "2026-01-05"
