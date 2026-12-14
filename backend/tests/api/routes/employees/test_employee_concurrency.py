from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient
from httpx import Response

from app.core.config import settings
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)


def test_concurrent_code_allocation_has_one_group_wide_winner(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    barrier = Barrier(2)

    def allocate(name: str) -> Response:
        barrier.wait()
        response = onboard_employee(
            client,
            normal_user_token_headers,
            assignment,
            code="Race-Employee",
            name=name,
        )
        assert "duplicate key" not in response.text
        return response

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(allocate, ["林岚", "同名员工"]))

    assert sorted(response.status_code for response in responses) == [201, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "EMPLOYEE_CODE_CONFLICT"
    assert client.get(EMPLOYEES_URL, headers=normal_user_token_headers).json()[
        "count"
    ] == 1


def test_department_deactivation_and_onboarding_are_serialized(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    _, department, _ = assignment
    department_url = (
        f"{settings.API_V1_STR}/administrative/departments/{department['id']}"
    )
    barrier = Barrier(2)

    def deactivate() -> Response:
        barrier.wait()
        return client.post(
            f"{department_url}/deactivate",
            headers=normal_user_token_headers,
            json={"version": department["version"]},
        )

    def onboard() -> Response:
        barrier.wait()
        return onboard_employee(
            client,
            normal_user_token_headers,
            assignment,
            code="RACE-DEPARTMENT-STATUS",
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        deactivation_future = executor.submit(deactivate)
        onboarding_future = executor.submit(onboard)
        deactivation = deactivation_future.result()
        onboarding = onboarding_future.result()

    assert deactivation.status_code == 200, deactivation.text
    if onboarding.status_code != 201:
        assert onboarding.status_code == 409, onboarding.text
        assert onboarding.json()["detail"]["code"] == "EMPLOYEE_DEPARTMENT_INACTIVE"
    assert client.get(department_url, headers=normal_user_token_headers).json()[
        "is_active"
    ] is False
