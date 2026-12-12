from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient
from httpx import Response

from app.core.config import settings
from tests.api.routes.positions.test_positions import (
    POSITIONS_URL,
    create_company,
    create_position,
)

COMPANIES_URL = f"{settings.API_V1_STR}/administrative/companies/"


def test_concurrent_edits_have_one_winner_and_one_version_conflict(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    position = create_position(
        client, normal_user_token_headers, str(company["id"]), "RACE-EDIT"
    ).json()
    url = f"{POSITIONS_URL}{position['id']}"
    barrier = Barrier(2)

    def edit(name: str) -> Response:
        barrier.wait()
        return client.patch(
            url,
            headers=normal_user_token_headers,
            json={"name": name, "version": 1},
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(edit, ["产品负责人", "高级产品负责人"]))

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "POSITION_VERSION_CONFLICT"
    winner = next(response for response in responses if response.status_code == 200)
    assert client.get(url, headers=normal_user_token_headers).json() == winner.json()


def test_concurrent_code_allocation_has_one_winner_per_company(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    barrier = Barrier(2)

    def allocate(name: str) -> Response:
        barrier.wait()
        response = create_position(
            client, normal_user_token_headers, company_id, "Race-01", name=name
        )
        assert "duplicate key" not in response.text
        return response

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(allocate, ["研发负责人", "产品负责人"]))

    assert sorted(response.status_code for response in responses) == [201, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "POSITION_CODE_CONFLICT"
    listed = client.get(
        POSITIONS_URL,
        headers=normal_user_token_headers,
        params={"company_id": company_id},
    )
    assert listed.json()["count"] == 1


def test_concurrent_code_corrections_have_one_unique_key_winner(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    positions = [
        create_position(client, normal_user_token_headers, company_id, code).json()
        for code in ["CORRECT-A", "CORRECT-B"]
    ]
    barrier = Barrier(2)

    def correct(position: dict[str, object]) -> Response:
        barrier.wait()
        return client.post(
            f"{POSITIONS_URL}{position['id']}/code",
            headers=normal_user_token_headers,
            json={"code": "Race-Target", "version": 1},
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(correct, positions))

    assert sorted(response.status_code for response in responses) == [200, 409]
    loser = next(response for response in responses if response.status_code == 409)
    assert loser.json()["detail"]["code"] == "POSITION_CODE_CONFLICT"
    assert "duplicate key" not in loser.text
    current = client.get(
        POSITIONS_URL,
        headers=normal_user_token_headers,
        params={"company_id": company_id},
    ).json()["data"]
    assert sum(item["code"] == "Race-Target" for item in current) == 1
    assert sum(item["version"] == 2 for item in current) == 1


def test_company_deactivation_and_position_creation_are_serialized(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    barrier = Barrier(2)

    def deactivate() -> Response:
        barrier.wait()
        return client.post(
            f"{COMPANIES_URL}{company_id}/deactivate",
            headers=normal_user_token_headers,
            json={"version": 1},
        )

    def create() -> Response:
        barrier.wait()
        return create_position(
            client, normal_user_token_headers, company_id, "RACE-STATUS"
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        deactivation_future = executor.submit(deactivate)
        create_future = executor.submit(create)
        deactivation = deactivation_future.result()
        creation = create_future.result()

    assert deactivation.status_code == 200, deactivation.text
    if creation.status_code != 201:
        assert creation.status_code == 409, creation.text
        assert creation.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_INACTIVE"
    assert (
        client.get(
            f"{COMPANIES_URL}{company_id}", headers=normal_user_token_headers
        ).json()["is_active"]
        is False
    )
