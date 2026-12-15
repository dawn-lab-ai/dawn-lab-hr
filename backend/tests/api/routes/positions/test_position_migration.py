import uuid

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from tests.api.routes.positions.test_positions import (
    POSITIONS_URL,
    create_company,
    create_position,
)

PREVIOUS_HEAD = "c5d2f6a91e40"


def test_position_upgrade_preserves_existing_archives_and_has_one_head(
    company_database: tuple[Config, Engine],
) -> None:
    config, engine = company_database
    command.upgrade(config, PREVIOUS_HEAD)
    company_id = uuid.uuid7()
    department_id = uuid.uuid7()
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
        connection.execute(
            text("INSERT INTO company_code_reservation (code_key) VALUES ('existing')")
        )
        connection.execute(
            text(
                "INSERT INTO company (id, code, code_key, name, is_active) "
                "VALUES (:id, 'EXISTING', 'existing', '远川科技', true)"
            ),
            {"id": company_id},
        )
        connection.execute(
            text(
                "INSERT INTO department_code_reservation (company_id, code_key) "
                "VALUES (:company_id, 'existing-dept')"
            ),
            {"company_id": company_id},
        )
        connection.execute(
            text(
                "INSERT INTO department "
                "(id, company_id, code, code_key, name, is_active) "
                "VALUES (:id, :company_id, 'EXISTING-DEPT', 'existing-dept', "
                "'研发部', true)"
            ),
            {"id": department_id, "company_id": company_id},
        )
        before_user = connection.execute(
            text('SELECT * FROM "user" WHERE id = :id'), {"id": user_id}
        ).one()
        before_company = connection.execute(
            text("SELECT * FROM company WHERE id = :id"), {"id": company_id}
        ).one()
        before_department = connection.execute(
            text("SELECT * FROM department WHERE id = :id"), {"id": department_id}
        ).one()

    command.upgrade(config, "head")

    with engine.connect() as connection:
        assert (
            connection.execute(
                text('SELECT * FROM "user" WHERE id = :id'), {"id": user_id}
            ).one()
            == before_user
        )
        assert (
            connection.execute(
                text("SELECT * FROM company WHERE id = :id"), {"id": company_id}
            ).one()
            == before_company
        )
        after_department = connection.execute(
            text("SELECT * FROM department WHERE id = :id"), {"id": department_id}
        ).one()
        assert after_department._mapping["manager_id"] is None
        assert all(
            after_department._mapping[column] == value
            for column, value in before_department._mapping.items()
        )
        revision = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one()
    heads = ScriptDirectory.from_config(config).get_heads()
    assert len(heads) == 1
    assert revision == heads[0]
    assert {"position", "position_code_reservation"} <= set(
        inspect(engine).get_table_names()
    )
    columns = {column["name"] for column in inspect(engine).get_columns("position")}
    assert columns == {
        "id",
        "company_id",
        "code",
        "code_key",
        "name",
        "is_active",
        "version",
    }
    assert not columns & {
        "default_department_id",
        "applicable_department_id",
        "salary_scheme_id",
    }


def test_position_database_constraints_and_permanent_reservations(
    company_engine: Engine,
) -> None:
    first_company_id = uuid.uuid7()
    second_company_id = uuid.uuid7()
    first_position_id = uuid.uuid7()
    second_position_id = uuid.uuid7()

    with company_engine.begin() as connection:
        for company_id, code in [
            (first_company_id, "COMPANY-A"),
            (second_company_id, "COMPANY-B"),
        ]:
            connection.execute(
                text(
                    "INSERT INTO company (id, code, code_key, name, is_active) "
                    "VALUES (:id, :code, :key, '远川科技', true)"
                ),
                {"id": company_id, "code": code, "key": code.casefold()},
            )
            connection.execute(
                text(
                    "INSERT INTO position_code_reservation (company_id, code_key) "
                    "VALUES (:company_id, 'shared')"
                ),
                {"company_id": company_id},
            )
        for position_id, company_id in [
            (first_position_id, first_company_id),
            (second_position_id, second_company_id),
        ]:
            connection.execute(
                text(
                    "INSERT INTO position "
                    "(id, company_id, code, code_key, name, is_active) "
                    "VALUES (:id, :company_id, 'SHARED', 'shared', '共享职位', true)"
                ),
                {"id": position_id, "company_id": company_id},
            )

        with pytest.raises(IntegrityError) as duplicate_current:
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO position "
                        "(id, company_id, code, code_key, name, is_active) "
                        "VALUES (:id, :company_id, 'shared', 'shared', '重复', true)"
                    ),
                    {"id": uuid.uuid7(), "company_id": first_company_id},
                )
        assert duplicate_current.value.orig.diag.constraint_name == (
            "position_company_code_unique"
        )

        with pytest.raises(IntegrityError) as duplicate_reservation:
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO position_code_reservation "
                        "(company_id, code_key) VALUES (:company_id, 'shared')"
                    ),
                    {"company_id": first_company_id},
                )
        assert duplicate_reservation.value.orig.diag.constraint_name == (
            "position_code_reservation_pkey"
        )

        with pytest.raises(IntegrityError) as company_delete:
            with connection.begin_nested():
                connection.execute(
                    text("DELETE FROM company WHERE id = :id"),
                    {"id": first_company_id},
                )
        assert company_delete.value.orig.sqlstate == "23001"

        connection.execute(text("DELETE FROM position"))
        connection.execute(text("DELETE FROM company"))

    with company_engine.connect() as connection:
        reservations = connection.execute(
            text(
                "SELECT company_id, code_key FROM position_code_reservation "
                "ORDER BY company_id"
            )
        ).all()
    assert {row.code_key for row in reservations} == {"shared"}
    assert {row.company_id for row in reservations} == {
        first_company_id,
        second_company_id,
    }


def test_position_downgrade_reupgrade_and_server_default(
    company_database: tuple[Config, Engine],
) -> None:
    config, engine = company_database
    command.upgrade(config, "head")
    company_id = uuid.uuid7()
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO company (id, code, code_key, name, is_active) "
                "VALUES (:id, 'ROUNDTRIP', 'roundtrip', '远川科技', true)"
            ),
            {"id": company_id},
        )

    command.downgrade(config, PREVIOUS_HEAD)
    assert "position" not in inspect(engine).get_table_names()
    assert "position_code_reservation" not in inspect(engine).get_table_names()

    command.upgrade(config, "head")
    position_id = uuid.uuid7()
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO position "
                "(id, company_id, code, code_key, name, is_active) "
                "VALUES (:id, :company_id, 'DEFAULTS', 'defaults', '共享职位', true)"
            ),
            {"id": position_id, "company_id": company_id},
        )
    with engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT version FROM position WHERE id = :id"), {"id": position_id}
            ).scalar_one()
            == 1
        )


def test_position_delete_maps_restrict_reference_to_stable_conflict(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    company = create_company(client, normal_user_token_headers)
    position = create_position(
        client, normal_user_token_headers, str(company["id"]), "REFERENCED"
    ).json()
    position_url = f"{POSITIONS_URL}{position['id']}"
    with company_engine.begin() as connection:
        # Employees arrive in a later slice. A temporary consumer verifies the
        # same PostgreSQL RESTRICT behavior through the public delete command.
        connection.execute(
            text(
                "CREATE TABLE position_reference_test ("
                "position_id UUID NOT NULL REFERENCES position(id) "
                "ON DELETE RESTRICT)"
            )
        )
        connection.execute(
            text("INSERT INTO position_reference_test (position_id) VALUES (:id)"),
            {"id": position["id"]},
        )

    protected = client.request(
        "DELETE",
        position_url,
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert protected.status_code == 409, protected.text
    assert protected.json()["detail"]["code"] == "POSITION_DELETE_PROTECTED"
    assert (
        client.get(position_url, headers=normal_user_token_headers).json() == position
    )

    with company_engine.begin() as connection:
        connection.execute(text("DELETE FROM position_reference_test"))
    deleted = client.request(
        "DELETE",
        position_url,
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert deleted.status_code == 204, deleted.text
