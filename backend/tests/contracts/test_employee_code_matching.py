"""Consumer-view tests for employee code matching through the contract.

A downstream module resolves external employee input to an internal identity
through ``find_employee_id_by_code``. Only the current code's comparison key
resolves; old codes, prefixes, substrings, and fuzzy variants never do.
"""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlmodel import Session

from app.contracts import find_employee_id_by_code
from tests.api.routes.employees.test_employee_code_correction import (
    correct_employee_code,
)
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)


def test_exact_current_code_resolves_the_internal_identity(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment = create_administrative_assignment(
        client, headers, company_code="CTC-MATCH"
    )
    created = onboard_employee(client, headers, assignment, code="CTC-0001").json()

    with Session(company_engine) as session:
        resolved = find_employee_id_by_code(session=session, code="CTC-0001")

    assert resolved == uuid.UUID(created["id"])


def test_equivalent_unicode_forms_of_the_current_code_resolve(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment = create_administrative_assignment(
        client, headers, company_code="CTC-EQUIV"
    )
    created = onboard_employee(client, headers, assignment, code="Café-0001").json()
    expected = uuid.UUID(created["id"])

    with Session(company_engine) as session:
        # Case folding, surrounding Unicode whitespace (ideographic space,
        # non-breaking space), and NFC-equivalent accents are the same
        # comparison key as the stored current code.
        resolved = [
            find_employee_id_by_code(session=session, code=variant)
            for variant in [
                "Café-0001",
                "café-0001",
                " CAFÉ-0001",
                "\u3000Cafe\u0301-0001\u00a0",
            ]
        ]

    assert resolved == [expected, expected, expected, expected]


def test_prefix_substring_and_fuzzy_queries_never_resolve(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment = create_administrative_assignment(
        client, headers, company_code="CTC-FUZZY"
    )
    onboard_employee(client, headers, assignment, code="CTC-0001")

    with Session(company_engine) as session:
        resolved = [
            find_employee_id_by_code(session=session, code=variant)
            for variant in [
                "CTC-000",  # prefix
                "CTC-0001-X",  # extension
                "TC-0001",  # substring
                "0001",  # suffix
                "CTC-0002",  # near miss
                "CTC",
                "",
            ]
        ]

    assert resolved == [None] * 7


def test_corrected_old_code_stops_resolving_and_never_becomes_an_alias(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment = create_administrative_assignment(
        client, headers, company_code="CTC-FIX"
    )
    created = onboard_employee(client, headers, assignment, code="CTC-OLD-1").json()
    corrected = correct_employee_code(client, headers, created, "CTC-NEW-1")
    assert corrected.status_code == 200, corrected.text

    with Session(company_engine) as session:
        old_key_variant = find_employee_id_by_code(session=session, code=" ctc-old-1")
        new_key_variant = find_employee_id_by_code(session=session, code="ctc-new-1")

    # The permanently reserved old code resolves to nothing, not even through
    # an equivalent comparison-key form; only the current code matches.
    assert old_key_variant is None
    assert new_key_variant == uuid.UUID(created["id"])


def test_deleted_miscreated_employee_keeps_its_code_unresolvable(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    assignment = create_administrative_assignment(
        client, headers, company_code="CTC-GONE"
    )
    created = onboard_employee(
        client, headers, assignment, code="CTC-GONE-1", status="active"
    ).json()
    deleted = client.request(
        "DELETE",
        f"{EMPLOYEES_URL}{created['id']}",
        headers=headers,
        json={"version": created["version"]},
    )
    assert deleted.status_code == 204, deleted.text

    with Session(company_engine) as session:
        resolved = find_employee_id_by_code(session=session, code="CTC-GONE-1")

    # The code stays permanently reserved but no longer points at anyone.
    assert resolved is None
