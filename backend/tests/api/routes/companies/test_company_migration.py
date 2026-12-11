import uuid

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from app.core.config import settings

PREVIOUS_HEAD = "d464f5951cc0"
COMPANY_HEAD = "a7c42e91f630"
COMPANIES_URL = f"{settings.API_V1_STR}/administrative/companies/"


def test_company_upgrade_from_previous_head_preserves_accounts(
    company_database: tuple[Config, Engine],
) -> None:
    config, engine = company_database
    command.upgrade(config, PREVIOUS_HEAD)
    user_id = uuid.uuid7()
    with engine.begin() as connection:
        connection.execute(
            text(
                'INSERT INTO "user" '
                "(id, user_code, is_active, is_superuser, full_name, "
                "hashed_password, created_at) VALUES "
                "(:id, :code, true, false, :name, 'existing-hash', "
                "'2026-01-01T00:00:00Z'::timestamptz)"
            ),
            {"id": user_id, "code": "existing-user", "name": "林岚"},
        )
        before = connection.execute(
            text('SELECT * FROM "user" WHERE id = :id'), {"id": user_id}
        ).one()

    command.upgrade(config, "head")

    with engine.connect() as connection:
        after = connection.execute(
            text('SELECT * FROM "user" WHERE id = :id'), {"id": user_id}
        ).one()
        revision = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one()
    assert after == before
    assert revision != PREVIOUS_HEAD
    assert {"company", "company_code_reservation"} <= set(
        inspect(engine).get_table_names()
    )


def test_company_code_constraints_and_reservation_outlive_company(
    company_engine: Engine,
) -> None:
    company_id = uuid.uuid7()
    with company_engine.begin() as connection:
        connection.execute(
            text("INSERT INTO company_code_reservation (code_key) VALUES ('retired')")
        )
        connection.execute(
            text(
                "INSERT INTO company (id, code, code_key, name, is_active) "
                "VALUES (:id, 'RETIRED', 'retired', '远川科技', true)"
            ),
            {"id": company_id},
        )
        connection.execute(
            text("DELETE FROM company WHERE id = :id"), {"id": company_id}
        )

        assert (
            connection.execute(
                text(
                    "SELECT COUNT(*) FROM company_code_reservation "
                    "WHERE code_key = 'retired'"
                )
            ).scalar_one()
            == 1
        )
        with pytest.raises(IntegrityError):
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO company_code_reservation (code_key) "
                        "VALUES ('retired')"
                    )
                )

        connection.execute(
            text(
                "INSERT INTO company (id, code, code_key, name, is_active) "
                "VALUES (:id, 'CURRENT', 'current', '远川科技', true)"
            ),
            {"id": uuid.uuid7()},
        )
        with pytest.raises(IntegrityError):
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO company (id, code, code_key, name, is_active) "
                        "VALUES (:id, 'current', 'current', '星澜制造', true)"
                    ),
                    {"id": uuid.uuid7()},
                )


def test_company_version_upgrade_preserves_existing_company_and_reservation(
    company_database: tuple[Config, Engine],
) -> None:
    config, engine = company_database
    command.upgrade(config, COMPANY_HEAD)
    company_id = uuid.uuid7()
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO company_code_reservation (code_key) VALUES ('existing')")
        )
        connection.execute(
            text(
                "INSERT INTO company (id, code, code_key, name, is_active) "
                "VALUES (:id, 'EXISTING', 'existing', '远川科技', false)"
            ),
            {"id": company_id},
        )

    command.upgrade(config, "head")

    with engine.connect() as connection:
        company = connection.execute(
            text(
                "SELECT id, code, code_key, name, is_active, version "
                "FROM company WHERE id = :id"
            ),
            {"id": company_id},
        ).one()
        reservation_count = connection.execute(
            text(
                "SELECT COUNT(*) FROM company_code_reservation "
                "WHERE code_key = 'existing'"
            )
        ).scalar_one()
    assert dict(company._mapping) == {
        "id": company_id,
        "code": "EXISTING",
        "code_key": "existing",
        "name": "远川科技",
        "is_active": False,
        "version": 1,
    }
    assert reservation_count == 1


def test_company_version_downgrade_and_reupgrade_preserves_company(
    company_database: tuple[Config, Engine],
) -> None:
    config, engine = company_database
    command.upgrade(config, "head")
    company_id = uuid.uuid7()
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO company_code_reservation (code_key) VALUES ('roundtrip')")
        )
        connection.execute(
            text(
                "INSERT INTO company (id, code, code_key, name, is_active) "
                "VALUES (:id, 'ROUNDTRIP', 'roundtrip', '远川科技', true)"
            ),
            {"id": company_id},
        )

    command.downgrade(config, COMPANY_HEAD)

    with engine.connect() as connection:
        columns = {column["name"] for column in inspect(engine).get_columns("company")}
        company = connection.execute(
            text("SELECT id, code, name, is_active FROM company WHERE id = :id"),
            {"id": company_id},
        ).one()
    assert "version" not in columns
    assert company == (company_id, "ROUNDTRIP", "远川科技", True)

    command.upgrade(config, "head")

    with engine.connect() as connection:
        restored = connection.execute(
            text("SELECT code, name, is_active, version FROM company WHERE id = :id"),
            {"id": company_id},
        ).one()
        reservation_count = connection.execute(
            text(
                "SELECT COUNT(*) FROM company_code_reservation "
                "WHERE code_key = 'roundtrip'"
            )
        ).scalar_one()
    assert restored == ("ROUNDTRIP", "远川科技", True, 1)
    assert reservation_count == 1


def test_company_delete_honors_restrict_foreign_key_without_cascade(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    created_response = client.post(
        COMPANIES_URL,
        headers=normal_user_token_headers,
        json={"code": "YC-REFERENCED", "name": "远川科技"},
    )
    assert created_response.status_code == 201, created_response.text
    created = created_response.json()
    company_url = f"{COMPANIES_URL}{created['id']}"
    with company_engine.begin() as connection:
        # No child archive exists in this slice. A temporary consumer supplies
        # the structural reference needed to verify PostgreSQL RESTRICT behavior.
        connection.execute(
            text(
                "CREATE TABLE company_reference_test ("
                "company_id UUID NOT NULL REFERENCES company(id) ON DELETE RESTRICT)"
            )
        )
        connection.execute(
            text("INSERT INTO company_reference_test (company_id) VALUES (:id)"),
            {"id": created["id"]},
        )

    protected = client.request(
        "DELETE",
        company_url,
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert protected.status_code == 409, protected.text
    assert protected.json()["detail"]["code"] == (
        "ADMIN_ORG_COMPANY_DELETE_PROTECTED"
    )
    current = client.get(company_url, headers=normal_user_token_headers)
    assert current.status_code == 200, current.text
    assert current.json() == created

    with company_engine.begin() as connection:
        connection.execute(text("DELETE FROM company_reference_test"))
    deleted = client.request(
        "DELETE",
        company_url,
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert deleted.status_code == 204, deleted.text
