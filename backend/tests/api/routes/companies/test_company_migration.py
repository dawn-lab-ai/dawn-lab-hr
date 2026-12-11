import uuid

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

PREVIOUS_HEAD = "d464f5951cc0"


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
