"""Public-command helpers shared by the consumer-view contract tests.

The contract tests act as a downstream module: they build every scenario
through the public HTTP commands and then read through the in-process
contract with their own session. These helpers only wrap existing public
commands; they never touch ORM state directly.
"""

from fastapi.testclient import TestClient
from httpx import Response

from tests.api.routes.cost_centers.test_cost_centers import (
    COMPANIES_URL,
    COST_CENTERS_URL,
    create_company,
    create_cost_center,
)
from tests.api.routes.departments.test_departments import (
    DEPARTMENTS_URL,
    create_department,
)
from tests.api.routes.employees.test_employee_code_correction import (
    correct_employee_code,
)
from tests.api.routes.employees.test_employee_rehire import rehire_employee
from tests.api.routes.employees.test_employee_termination import terminate_employee
from tests.api.routes.employees.test_employees import (
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import (
    POSITIONS_URL,
    create_position,
)

__all__ = [
    "COMPANIES_URL",
    "COST_CENTERS_URL",
    "DEPARTMENTS_URL",
    "POSITIONS_URL",
    "create_administrative_assignment",
    "create_company",
    "create_cost_center",
    "create_department",
    "create_position",
    "correct_employee_code",
    "deactivate_company",
    "deactivate_cost_center",
    "deactivate_department",
    "deactivate_position",
    "onboard_employee",
    "rehire_employee",
    "terminate_employee",
]


def deactivate_company(
    client: TestClient, headers: dict[str, str], company: dict[str, object]
) -> Response:
    return client.post(
        f"{COMPANIES_URL}{company['id']}/deactivate",
        headers=headers,
        json={"version": company["version"]},
    )


def deactivate_department(
    client: TestClient, headers: dict[str, str], department: dict[str, object]
) -> Response:
    return client.post(
        f"{DEPARTMENTS_URL}{department['id']}/deactivate",
        headers=headers,
        json={"version": department["version"]},
    )


def deactivate_position(
    client: TestClient, headers: dict[str, str], position: dict[str, object]
) -> Response:
    return client.post(
        f"{POSITIONS_URL}{position['id']}/deactivate",
        headers=headers,
        json={"version": position["version"]},
    )


def deactivate_cost_center(
    client: TestClient, headers: dict[str, str], cost_center: dict[str, object]
) -> Response:
    return client.post(
        f"{COST_CENTERS_URL}{cost_center['id']}/deactivate",
        headers=headers,
        json={"version": cost_center["version"]},
    )
