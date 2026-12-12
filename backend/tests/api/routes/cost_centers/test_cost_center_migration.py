import uuid

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_company,
    create_cost_center,
)

PREVIOUS_HEAD = "9f3c2a17d4e8"


def test_cost_center_upgrade_preserves_existing_company_and_account(
    company_database: tuple[Config, Engine],
) -> None:
    config, engine = company_database
    command.upgrade(config, PREVIOUS_HEAD)
    company_id = uuid.uuid7()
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
        before_user = connection.execute(
            text('SELECT * FROM "user" WHERE id = :id'), {"id": user_id}
        ).one()
        before_company = connection.execute(
            text("SELECT * FROM company WHERE id = :id"), {"id": company_id}
        ).one()

    command.upgrade(config, "head")

    with engine.connect() as connection:
        after_user = connection.execute(
            text('SELECT * FROM "user" WHERE id = :id'), {"id": user_id}
        ).one()
        after_company = connection.execute(
            text("SELECT * FROM company WHERE id = :id"), {"id": company_id}
        ).one()
        revision = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one()
    assert after_user == before_user
    assert after_company == before_company
    heads = ScriptDirectory.from_config(config).get_heads()
    assert len(heads) == 1
    assert revision == heads[0]
    assert {"cost_center", "cost_center_code_reservation"} <= set(
        inspect(engine).get_table_names()
    )


def test_cost_center_database_constraints_and_permanent_reservations(
    company_engine: Engine,
) -> None:
    first_company_id = uuid.uuid7()
    second_company_id = uuid.uuid7()
    first_root_id = uuid.uuid7()
    second_root_id = uuid.uuid7()
    child_id = uuid.uuid7()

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
        for company_id in [first_company_id, second_company_id]:
            connection.execute(
                text(
                    "INSERT INTO cost_center_code_reservation (company_id, code_key) "
                    "VALUES (:company_id, 'shared')"
                ),
                {"company_id": company_id},
            )
        for cost_center_id, company_id in [
            (first_root_id, first_company_id),
            (second_root_id, second_company_id),
        ]:
            connection.execute(
                text(
                    "INSERT INTO cost_center "
                    "(id, company_id, code, code_key, name, is_active) "
                    "VALUES (:id, :company_id, 'SHARED', 'shared', '研发成本', true)"
                ),
                {"id": cost_center_id, "company_id": company_id},
            )

        with pytest.raises(IntegrityError) as duplicate_current:
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO cost_center "
                        "(id, company_id, code, code_key, name, is_active) "
                        "VALUES (:id, :company_id, 'shared', 'shared', '重复', true)"
                    ),
                    {"id": uuid.uuid7(), "company_id": first_company_id},
                )
        assert duplicate_current.value.orig.diag.constraint_name == (
            "cost_center_company_code_unique"
        )

        with pytest.raises(IntegrityError) as duplicate_reservation:
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO cost_center_code_reservation "
                        "(company_id, code_key) VALUES (:company_id, 'shared')"
                    ),
                    {"company_id": first_company_id},
                )
        assert duplicate_reservation.value.orig.diag.constraint_name == (
            "cost_center_code_reservation_pkey"
        )

        with pytest.raises(IntegrityError) as cross_company:
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO cost_center "
                        "(id, company_id, code, code_key, name, parent_id, is_active) "
                        "VALUES (:id, :company_id, 'CROSS', 'cross', '跨公司', "
                        ":parent_id, true)"
                    ),
                    {
                        "id": uuid.uuid7(),
                        "company_id": second_company_id,
                        "parent_id": first_root_id,
                    },
                )
        assert cross_company.value.orig.diag.constraint_name == (
            "cost_center_parent_company_fk"
        )

        self_id = uuid.uuid7()
        with pytest.raises(IntegrityError) as self_reference:
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO cost_center "
                        "(id, company_id, code, code_key, name, parent_id, is_active) "
                        "VALUES (:id, :company_id, 'SELF', 'self', '自引用', "
                        ":id, true)"
                    ),
                    {"id": self_id, "company_id": first_company_id},
                )
        assert self_reference.value.orig.diag.constraint_name == (
            "cost_center_parent_not_self_check"
        )

        connection.execute(
            text(
                "INSERT INTO cost_center "
                "(id, company_id, code, code_key, name, parent_id, is_active) "
                "VALUES (:id, :company_id, 'CHILD', 'child', '下级', "
                ":parent_id, true)"
            ),
            {
                "id": child_id,
                "company_id": first_company_id,
                "parent_id": first_root_id,
            },
        )
        with pytest.raises(IntegrityError) as parent_delete:
            with connection.begin_nested():
                connection.execute(
                    text("DELETE FROM cost_center WHERE id = :id"),
                    {"id": first_root_id},
                )
        assert parent_delete.value.orig.diag.constraint_name == (
            "cost_center_parent_company_fk"
        )
        with pytest.raises(IntegrityError) as company_delete:
            with connection.begin_nested():
                connection.execute(
                    text("DELETE FROM company WHERE id = :id"),
                    {"id": first_company_id},
                )
        assert company_delete.value.orig.sqlstate == "23001"

        connection.execute(
            text("DELETE FROM cost_center WHERE id = :id"), {"id": child_id}
        )
        connection.execute(text("DELETE FROM cost_center"))
        connection.execute(text("DELETE FROM company"))

    with company_engine.connect() as connection:
        reservations = connection.execute(
            text(
                "SELECT company_id, code_key FROM cost_center_code_reservation "
                "ORDER BY company_id"
            )
        ).all()
    assert {row.code_key for row in reservations} == {"shared"}
    assert {row.company_id for row in reservations} == {
        first_company_id,
        second_company_id,
    }


def test_cost_center_downgrade_reupgrade_and_server_defaults(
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
    assert "cost_center" not in inspect(engine).get_table_names()
    assert "cost_center_code_reservation" not in inspect(engine).get_table_names()
    with engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT code FROM company WHERE id = :id"), {"id": company_id}
            ).scalar_one()
            == "ROUNDTRIP"
        )

    command.upgrade(config, "head")
    cost_center_id = uuid.uuid7()
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO cost_center "
                "(id, company_id, code, code_key, name, is_active) "
                "VALUES (:id, :company_id, 'DEFAULTS', 'defaults', '研发成本', true)"
            ),
            {"id": cost_center_id, "company_id": company_id},
        )
    with engine.connect() as connection:
        restored = connection.execute(
            text("SELECT sort_order, version FROM cost_center WHERE id = :id"),
            {"id": cost_center_id},
        ).one()
    assert restored == (0, 1)


def test_cost_center_delete_maps_restrict_reference_to_stable_conflict(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    company = create_company(client, normal_user_token_headers)
    cost_center = create_cost_center(
        client, normal_user_token_headers, str(company["id"]), "REFERENCED"
    ).json()
    cost_center_url = f"{COST_CENTERS_URL}{cost_center['id']}"
    with company_engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE cost_center_reference_test ("
                "cost_center_id UUID NOT NULL REFERENCES cost_center(id) "
                "ON DELETE RESTRICT)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO cost_center_reference_test (cost_center_id) VALUES (:id)"
            ),
            {"id": cost_center["id"]},
        )

    protected = client.request(
        "DELETE",
        cost_center_url,
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert protected.status_code == 409, protected.text
    assert protected.json()["detail"]["code"] == ("COST_CENTER_DELETE_PROTECTED")
    assert (
        client.get(cost_center_url, headers=normal_user_token_headers).json()
        == cost_center
    )

    with company_engine.begin() as connection:
        connection.execute(text("DELETE FROM cost_center_reference_test"))
    deleted = client.request(
        "DELETE",
        cost_center_url,
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert deleted.status_code == 204, deleted.text
