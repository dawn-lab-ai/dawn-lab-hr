"""Consumer-view tests for the transaction rule of the contract.

A downstream module calls the contract inside its own transaction. The
contract joins that transaction: reads see the caller's session, no call ever
commits the caller's work, and the session stays usable after the caller
rolls back.
"""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlmodel import Session

from app.contracts import find_employee_id_by_code, get_employee_view
from tests.api.routes.employees.test_employees import (
    create_administrative_assignment,
    onboard_employee,
)


def test_contract_reads_share_the_caller_transaction_without_committing(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment = create_administrative_assignment(
        client, headers, company_code="CTC-TX"
    )
    employee = onboard_employee(client, headers, assignment, code="CTC-TX-EMP").json()
    employee_id = uuid.UUID(employee["id"])

    with Session(company_engine) as session:
        resolved = find_employee_id_by_code(session=session, code="CTC-TX-EMP")
        assert resolved == employee_id
        assert session.in_transaction()

        view = get_employee_view(session=session, employee_id=employee_id)
        assert view is not None
        # A read-only contract never ends the caller's transaction with an
        # inner commit.
        assert session.in_transaction()

        session.rollback()
        # The caller regains a clean, usable transaction after rolling back.
        again = find_employee_id_by_code(session=session, code="CTC-TX-EMP")
        assert again == employee_id
        assert get_employee_view(session=session, employee_id=employee_id) is not None
