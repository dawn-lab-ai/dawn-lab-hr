"""Consumer-level verification for the public company assignment contract."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.administrative.schemas import CompanyPublic
from app.administrative.service import require_active_company_for_assignment
from app.api.deps import CurrentUser, SessionDep
from app.core.config import settings
from app.main import app

COMPANIES_URL = f"{settings.API_V1_STR}/administrative/companies/"
CONSUMER_URL = "/api/v1/administrative/company-assignment-contract-test"


def assignment_count(engine: Engine) -> int:
    with engine.connect() as connection:
        return connection.execute(
            text("SELECT COUNT(*) FROM company_assignment_contract_test")
        ).scalar_one()


def test_inactive_company_rejects_new_assignment_with_stable_conflict(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    # A temporary consumer exercises the cross-module contract through the same
    # FastAPI dependencies and exception handlers without adding a production
    # test-only endpoint or a parallel application-service unit-test seam.
    @app.post(
        f"{CONSUMER_URL}/{{company_id}}",
        response_model=CompanyPublic,
        tags=["administrative"],
    )
    def accept_assignment(
        company_id: uuid.UUID,
        session: SessionDep,
        _current_user: CurrentUser,
    ) -> CompanyPublic:
        company = require_active_company_for_assignment(
            session=session, company_id=company_id
        )
        session.execute(
            text(
                "INSERT INTO company_assignment_contract_test (company_id) "
                "VALUES (:company_id)"
            ),
            {"company_id": company_id},
        )
        # The consumer owns its outer transaction. The guard's row lock must
        # remain held through this insert and commit to exclude deactivation.
        session.commit()
        return company

    consumer_route = app.routes[-1]
    app.routes.remove(consumer_route)
    app.routes.insert(0, consumer_route)
    try:
        with company_engine.begin() as connection:
            connection.execute(
                text(
                    "CREATE TABLE company_assignment_contract_test ("
                    "company_id UUID NOT NULL REFERENCES company(id) "
                    "ON DELETE RESTRICT)"
                )
            )
        created_response = client.post(
            COMPANIES_URL,
            headers=normal_user_token_headers,
            json={"code": "YC-ASSIGNMENT", "name": "远川科技"},
        )
        assert created_response.status_code == 201, created_response.text
        company = created_response.json()
        assignment_url = f"{CONSUMER_URL}/{company['id']}"

        accepted = client.post(assignment_url, headers=normal_user_token_headers)
        assert accepted.status_code == 200, accepted.text
        assert accepted.json() == company
        assert assignment_count(company_engine) == 1

        deactivated = client.post(
            f"{COMPANIES_URL}{company['id']}/deactivate",
            headers=normal_user_token_headers,
            json={"version": company["version"]},
        )
        assert deactivated.status_code == 200, deactivated.text
        assert assignment_count(company_engine) == 1

        blocked = client.post(assignment_url, headers=normal_user_token_headers)
        assert blocked.status_code == 409, blocked.text
        assert blocked.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_INACTIVE"
        assert assignment_count(company_engine) == 1

        reactivated = client.post(
            f"{COMPANIES_URL}{company['id']}/reactivate",
            headers=normal_user_token_headers,
            json={"version": deactivated.json()["version"]},
        )
        assert reactivated.status_code == 200, reactivated.text
        assert assignment_count(company_engine) == 1
        accepted_again = client.post(
            assignment_url, headers=normal_user_token_headers
        )
        assert accepted_again.status_code == 200, accepted_again.text
        assert accepted_again.json() == reactivated.json()
        assert assignment_count(company_engine) == 2

        barrier = Barrier(2)

        def assign() -> Response:
            barrier.wait()
            return client.post(assignment_url, headers=normal_user_token_headers)

        def deactivate() -> Response:
            barrier.wait()
            return client.post(
                f"{COMPANIES_URL}{company['id']}/deactivate",
                headers=normal_user_token_headers,
                json={"version": reactivated.json()["version"]},
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            assignment_future = executor.submit(assign)
            deactivation_future = executor.submit(deactivate)
            racing_assignment = assignment_future.result()
            racing_deactivation = deactivation_future.result()

        assert racing_deactivation.status_code == 200, racing_deactivation.text
        if racing_assignment.status_code == 200:
            # Assignment won the row lock and committed before deactivation.
            assert assignment_count(company_engine) == 3
        else:
            # Deactivation won; the waiting assignment rechecked and failed.
            assert racing_assignment.status_code == 409, racing_assignment.text
            assert racing_assignment.json()["detail"]["code"] == (
                "ADMIN_ORG_COMPANY_INACTIVE"
            )
            assert assignment_count(company_engine) == 2
        current = client.get(
            f"{COMPANIES_URL}{company['id']}", headers=normal_user_token_headers
        )
        assert current.status_code == 200, current.text
        assert current.json()["is_active"] is False
    finally:
        app.routes.remove(consumer_route)
