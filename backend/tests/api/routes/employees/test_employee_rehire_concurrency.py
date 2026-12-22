from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier

from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy.engine import Engine

from tests.api.routes.cost_centers.test_cost_center_lock_rechecks import (
    run_after_other_command,
)
from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_cost_center,
)
from tests.api.routes.employees.test_employee_rehire import rehire_employee
from tests.api.routes.employees.test_employee_termination import terminate_employee
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)


def terminated_employee_in_company(
    client: TestClient,
    headers: dict[str, str],
    *,
    company_code: str,
) -> tuple[
    tuple[dict[str, object], dict[str, object], dict[str, object]],
    dict[str, object],
]:
    assignment = create_administrative_assignment(
        client, headers, company_code=company_code
    )
    employee = onboard_employee(
        client,
        headers,
        assignment,
        code=f"{company_code}-EMPLOYEE",
        status="active",
    ).json()
    termination = terminate_employee(client, headers, employee)
    assert termination.status_code == 200, termination.text
    return assignment, termination.json()


# The helper terminates on the processing date, so the same-day rehire date
# is the earliest allowed confirmation date in every race below.
PROCESSING_DATE = datetime.now(UTC).date().isoformat()


def test_rehire_and_ordinary_edit_have_one_version_winner(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    assignment, employee = terminated_employee_in_company(
        client, headers, company_code="REHIRE-RACE-EDIT"
    )
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    barrier = Barrier(2)

    def edit() -> Response:
        barrier.wait()
        return client.patch(
            employee_url,
            headers=headers,
            json={"name": "并发普通编辑", "version": employee["version"]},
        )

    def rehire() -> Response:
        barrier.wait()
        return rehire_employee(
            client, headers, employee, assignment, hire_date=PROCESSING_DATE
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        edit_future = executor.submit(edit)
        rehire_future = executor.submit(rehire)
        responses = [edit_future.result(), rehire_future.result()]

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    winner = next(response for response in responses if response.status_code == 200)
    assert winner.json()["version"] == employee["version"] + 1
    assert client.get(employee_url, headers=headers).json() == winner.json()


def test_rehire_rereads_version_after_waiting_for_company_graph_lock(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment, employee = terminated_employee_in_company(
        client, headers, company_code="REHIRE-LOCK-VERSION"
    )
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"

    stale_rehire, fresh_edit = run_after_other_command(
        engine=company_engine,
        waiting_command=lambda: rehire_employee(
            client, headers, employee, assignment, hire_date=PROCESSING_DATE
        ),
        other_command=lambda: client.patch(
            employee_url,
            headers=headers,
            json={"name": "等待期间已提交的新版本", "version": employee["version"]},
        ),
    )

    assert fresh_edit.status_code == 200, fresh_edit.text
    assert stale_rehire.status_code == 409, stale_rehire.text
    assert stale_rehire.json()["detail"]["code"] == "EMPLOYEE_VERSION_CONFLICT"
    assert client.get(employee_url, headers=headers).json() == fresh_edit.json()


def test_rehire_rechecks_kept_cost_center_after_waiting_for_graph_lock(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment = create_administrative_assignment(
        client, headers, company_code="REHIRE-LOCK-COST"
    )
    cost_center = create_cost_center(
        client,
        headers,
        str(assignment[0]["id"]),
        "REHIRE-LOCK-COST-CENTER",
    ).json()
    onboarded = onboard_employee(
        client,
        headers,
        assignment,
        code="REHIRE-LOCK-COST-EMPLOYEE",
        status="active",
        cost_center_id=cost_center["id"],
    )
    assert onboarded.status_code == 201, onboarded.text
    termination = terminate_employee(client, headers, onboarded.json())
    assert termination.status_code == 200, termination.text
    employee = termination.json()
    employee_url = f"{EMPLOYEES_URL}{employee['id']}"
    before = client.get(employee_url, headers=headers).json()
    assert before["cost_center"]["id"] == cost_center["id"]

    stale_rehire, deactivation = run_after_other_command(
        engine=company_engine,
        waiting_command=lambda: rehire_employee(
            client,
            headers,
            employee,
            assignment,
            cost_assignment="keep",
            hire_date=PROCESSING_DATE,
        ),
        other_command=lambda: client.post(
            f"{COST_CENTERS_URL}{cost_center['id']}/deactivate",
            headers=headers,
            json={"version": cost_center["version"]},
        ),
    )

    assert deactivation.status_code == 200, deactivation.text
    assert stale_rehire.status_code == 409, stale_rehire.text
    assert stale_rehire.json()["detail"]["code"] == "EMPLOYEE_COST_CENTER_INACTIVE"
    # Only the embedded center availability moved with the parallel
    # deactivation; the complete termination snapshot itself is untouched.
    current = client.get(employee_url, headers=headers).json()
    assert current == {
        **before,
        "cost_center": {**before["cost_center"], "is_active": False},
    }
