import uuid

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from tests.api.routes.cost_centers.test_cost_centers import create_cost_center
from tests.api.routes.employees.test_employees import (
    create_administrative_assignment,
    onboard_employee,
)
from tests.api.routes.positions.test_positions import create_company

PREVIOUS_HEAD = "4d6a1c83b7f2"


def insert_employee(
    connection: Connection,
    *,
    employee_id: uuid.UUID,
    company_id: uuid.UUID,
    department_id: uuid.UUID,
    position_id: uuid.UUID,
    code: str = "EMPLOYEE",
    code_key: str | None = None,
    name: str = "林岚",
    gender: str | None = None,
    status: str = "probation",
    hire_date: str = "2026-01-01",
    termination_date: str | None = None,
    supervisor_id: uuid.UUID | None = None,
    cost_center_id: uuid.UUID | None = None,
) -> None:
    connection.execute(
        text(
            "INSERT INTO employee "
            "(id, code, code_key, name, gender, status, hire_date, "
            "termination_date, company_id, department_id, position_id, "
            "supervisor_id, cost_center_id) VALUES "
            "(:id, :code, :code_key, :name, :gender, :status, :hire_date, "
            ":termination_date, :company_id, :department_id, :position_id, "
            ":supervisor_id, :cost_center_id)"
        ),
        {
            "id": employee_id,
            "code": code,
            "code_key": code_key if code_key is not None else code.casefold(),
            "name": name,
            "gender": gender,
            "status": status,
            "hire_date": hire_date,
            "termination_date": termination_date,
            "company_id": company_id,
            "department_id": department_id,
            "position_id": position_id,
            "supervisor_id": supervisor_id,
            "cost_center_id": cost_center_id,
        },
    )


def insert_base_archives(connection: Connection) -> dict[str, uuid.UUID]:
    ids = {name: uuid.uuid7() for name in [
        "company_a",
        "company_b",
        "department_a",
        "department_b",
        "position_a",
        "position_b",
        "cost_root_b",
        "cost_child_b",
    ]}
    for key, code in [("company_a", "COMPANY-A"), ("company_b", "COMPANY-B")]:
        connection.execute(
            text(
                "INSERT INTO company (id, code, code_key, name, is_active) "
                "VALUES (:id, :code, :key, '远川科技', true)"
            ),
            {"id": ids[key], "code": code, "key": code.casefold()},
        )
    for company_key, department_key, position_key, code in [
        ("company_a", "department_a", "position_a", "A"),
        ("company_b", "department_b", "position_b", "B"),
    ]:
        connection.execute(
            text(
                "INSERT INTO department "
                "(id, company_id, code, code_key, name, is_active) VALUES "
                "(:id, :company_id, :code, :key, '研发部', true)"
            ),
            {
                "id": ids[department_key],
                "company_id": ids[company_key],
                "code": f"DEPT-{code}",
                "key": f"dept-{code.casefold()}",
            },
        )
        connection.execute(
            text(
                "INSERT INTO position "
                "(id, company_id, code, code_key, name, is_active) VALUES "
                "(:id, :company_id, :code, :key, '产品负责人', true)"
            ),
            {
                "id": ids[position_key],
                "company_id": ids[company_key],
                "code": f"POS-{code}",
                "key": f"pos-{code.casefold()}",
            },
        )
    connection.execute(
        text(
            "INSERT INTO cost_center "
            "(id, company_id, code, code_key, name, is_active) VALUES "
            "(:id, :company_id, 'COST-ROOT', 'cost-root', '研发成本', true)"
        ),
        {"id": ids["cost_root_b"], "company_id": ids["company_b"]},
    )
    connection.execute(
        text(
            "INSERT INTO cost_center "
            "(id, company_id, code, code_key, name, parent_id, is_active) "
            "VALUES (:id, :company_id, 'COST-CHILD', 'cost-child', "
            "'研发成本', :parent_id, true)"
        ),
        {
            "id": ids["cost_child_b"],
            "company_id": ids["company_b"],
            "parent_id": ids["cost_root_b"],
        },
    )
    return ids


def test_employee_upgrade_preserves_existing_archives_and_has_one_head(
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
                "(:id, 'existing-user', true, false, '林岚', 'existing-hash', "
                "'2026-01-01T00:00:00Z'::timestamptz)"
            ),
            {"id": user_id},
        )
        ids = insert_base_archives(connection)
        before = {
            table: connection.execute(
                text(f'SELECT * FROM "{table}" ORDER BY id')
            ).all()
            for table in ["user", "company", "department", "position", "cost_center"]
        }

    command.upgrade(config, "head")

    with engine.connect() as connection:
        after = {
            table: connection.execute(
                text(f'SELECT * FROM "{table}" ORDER BY id')
            ).all()
            for table in ["user", "company", "department", "position", "cost_center"]
        }
        revision = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one()
    for table in before:
        assert len(after[table]) == len(before[table])
        for before_row, after_row in zip(before[table], after[table], strict=True):
            assert all(
                after_row._mapping[column] == value
                for column, value in before_row._mapping.items()
            )
    for table in ["department", "cost_center"]:
        assert all(row._mapping["manager_id"] is None for row in after[table])
    heads = ScriptDirectory.from_config(config).get_heads()
    assert len(heads) == 1
    assert revision == heads[0]
    assert {"employee", "employee_code_reservation"} <= set(
        inspect(engine).get_table_names()
    )
    columns = {column["name"] for column in inspect(engine).get_columns("employee")}
    assert columns == {
        "id",
        "code",
        "code_key",
        "name",
        "gender",
        "status",
        "hire_date",
        "termination_date",
        "company_id",
        "department_id",
        "position_id",
        "supervisor_id",
        "cost_center_id",
        "version",
    }
    assert not columns & {"user_id", "login_account", "cost_company_id"}
    assert ids["company_a"] != ids["company_b"]


def test_employee_database_code_relationship_and_delete_constraints(
    company_engine: Engine,
) -> None:
    employee_id = uuid.uuid7()
    supervisor_id = uuid.uuid7()
    with company_engine.begin() as connection:
        ids = insert_base_archives(connection)
        insert_employee(
            connection,
            employee_id=supervisor_id,
            company_id=ids["company_b"],
            department_id=ids["department_b"],
            position_id=ids["position_b"],
            code="SUPERVISOR-B",
        )
        connection.execute(
            text("INSERT INTO employee_code_reservation (code_key) VALUES ('shared')")
        )
        insert_employee(
            connection,
            employee_id=employee_id,
            company_id=ids["company_a"],
            department_id=ids["department_a"],
            position_id=ids["position_a"],
            code="SHARED",
            status="terminated",
            termination_date="2026-01-01",
            supervisor_id=supervisor_id,
            cost_center_id=ids["cost_child_b"],
        )
        # Cross-company cost is required. A simple supervisor FK is also
        # intentional so later terminated snapshots cannot block supervisor moves.
        stored = connection.execute(
            text(
                "SELECT company_id, cost_center_id, supervisor_id "
                "FROM employee WHERE id = :id"
            ),
            {"id": employee_id},
        ).one()
        assert stored == (
            ids["company_a"],
            ids["cost_child_b"],
            supervisor_id,
        )

        with pytest.raises(IntegrityError) as duplicate_current:
            with connection.begin_nested():
                insert_employee(
                    connection,
                    employee_id=uuid.uuid7(),
                    company_id=ids["company_b"],
                    department_id=ids["department_b"],
                    position_id=ids["position_b"],
                    code="shared",
                )
        assert duplicate_current.value.orig.diag.constraint_name == (
            "employee_code_unique"
        )

        with pytest.raises(IntegrityError) as duplicate_reservation:
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO employee_code_reservation (code_key) "
                        "VALUES ('shared')"
                    )
                )
        assert duplicate_reservation.value.orig.diag.constraint_name == (
            "employee_code_reservation_pkey"
        )

        with pytest.raises(IntegrityError) as cross_company_department:
            with connection.begin_nested():
                insert_employee(
                    connection,
                    employee_id=uuid.uuid7(),
                    company_id=ids["company_a"],
                    department_id=ids["department_b"],
                    position_id=ids["position_a"],
                    code="CROSS-DEPARTMENT",
                )
        assert cross_company_department.value.orig.diag.constraint_name == (
            "employee_department_company_fk"
        )

        with pytest.raises(IntegrityError) as cross_company_position:
            with connection.begin_nested():
                insert_employee(
                    connection,
                    employee_id=uuid.uuid7(),
                    company_id=ids["company_a"],
                    department_id=ids["department_a"],
                    position_id=ids["position_b"],
                    code="CROSS-POSITION",
                )
        assert cross_company_position.value.orig.diag.constraint_name == (
            "employee_position_company_fk"
        )

        self_id = uuid.uuid7()
        with pytest.raises(IntegrityError) as self_reference:
            with connection.begin_nested():
                insert_employee(
                    connection,
                    employee_id=self_id,
                    company_id=ids["company_a"],
                    department_id=ids["department_a"],
                    position_id=ids["position_a"],
                    code="SELF-SUPERVISOR",
                    supervisor_id=self_id,
                )
        assert self_reference.value.orig.diag.constraint_name == (
            "employee_supervisor_not_self_check"
        )

        for table, target_id, constraint in [
            ("cost_center", ids["cost_child_b"], "employee_cost_center_id_fkey"),
            ("employee", supervisor_id, "employee_supervisor_id_fkey"),
            ("department", ids["department_a"], "employee_department_company_fk"),
            ("position", ids["position_a"], "employee_position_company_fk"),
        ]:
            with pytest.raises(IntegrityError) as protected_delete:
                with connection.begin_nested():
                    connection.execute(
                        text(f"DELETE FROM {table} WHERE id = :id"), {"id": target_id}
                    )
            assert protected_delete.value.orig.diag.constraint_name == constraint

        with pytest.raises(IntegrityError) as company_delete:
            with connection.begin_nested():
                connection.execute(
                    text("DELETE FROM company WHERE id = :id"),
                    {"id": ids["company_a"]},
                )
        assert company_delete.value.orig.sqlstate == "23001"


def test_employee_status_date_constraints_and_permanent_reservations(
    company_engine: Engine,
) -> None:
    with company_engine.begin() as connection:
        ids = insert_base_archives(connection)
        common = {
            "company_id": ids["company_a"],
            "department_id": ids["department_a"],
            "position_id": ids["position_a"],
        }
        invalid_cases = [
            ({"status": "pending"}, "employee_status_check"),
            ({"gender": "other"}, "employee_gender_check"),
            (
                {"status": "probation", "termination_date": "2026-01-01"},
                "employee_status_dates_check",
            ),
            (
                {"status": "active", "termination_date": "2026-01-01"},
                "employee_status_dates_check",
            ),
            ({"status": "terminated"}, "employee_status_dates_check"),
            (
                {"status": "terminated", "termination_date": "2025-12-31"},
                "employee_status_dates_check",
            ),
        ]
        for index, (overrides, constraint) in enumerate(invalid_cases):
            with pytest.raises(IntegrityError) as invalid:
                with connection.begin_nested():
                    insert_employee(
                        connection,
                        employee_id=uuid.uuid7(),
                        code=f"INVALID-{index}",
                        **common,
                        **overrides,
                    )
            assert invalid.value.orig.diag.constraint_name == constraint

        for status in ["probation", "active"]:
            insert_employee(
                connection,
                employee_id=uuid.uuid7(),
                code=f"VALID-{status}",
                status=status,
                **common,
            )
        terminated_id = uuid.uuid7()
        insert_employee(
            connection,
            employee_id=terminated_id,
            code="VALID-TERMINATED",
            status="terminated",
            termination_date="2026-01-01",
            **common,
        )

        retired_id = uuid.uuid7()
        connection.execute(
            text("INSERT INTO employee_code_reservation (code_key) VALUES ('retired')")
        )
        insert_employee(
            connection,
            employee_id=retired_id,
            code="RETIRED",
            **common,
        )
        connection.execute(
            text("DELETE FROM employee WHERE id = :id"), {"id": retired_id}
        )
        assert connection.execute(
            text(
                "SELECT COUNT(*) FROM employee_code_reservation "
                "WHERE code_key = 'retired'"
            )
        ).scalar_one() == 1
        with pytest.raises(IntegrityError):
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO employee_code_reservation (code_key) "
                        "VALUES ('retired')"
                    )
                )


def test_employee_downgrade_reupgrade_and_server_default(
    company_database: tuple[Config, Engine],
) -> None:
    config, engine = company_database
    command.upgrade(config, "head")
    with engine.begin() as connection:
        ids = insert_base_archives(connection)

    command.downgrade(config, PREVIOUS_HEAD)

    table_names = set(inspect(engine).get_table_names())
    assert "employee" not in table_names
    assert "employee_code_reservation" not in table_names
    position_uniques = {
        constraint["name"]
        for constraint in inspect(engine).get_unique_constraints("position")
    }
    assert "position_id_company_unique" not in position_uniques
    assert "position_company_code_unique" in position_uniques
    with engine.connect() as connection:
        assert connection.execute(
            text("SELECT code FROM company WHERE id = :id"),
            {"id": ids["company_a"]},
        ).scalar_one() == "COMPANY-A"

    command.upgrade(config, "head")
    employee_id = uuid.uuid7()
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO employee_code_reservation (code_key) VALUES ('defaults')")
        )
        insert_employee(
            connection,
            employee_id=employee_id,
            company_id=ids["company_a"],
            department_id=ids["department_a"],
            position_id=ids["position_a"],
            code="DEFAULTS",
        )
    with engine.connect() as connection:
        restored = connection.execute(
            text(
                "SELECT version, termination_date, supervisor_id, cost_center_id "
                "FROM employee WHERE id = :id"
            ),
            {"id": employee_id},
        ).one()
    assert restored == (1, None, None, None)


def test_employee_references_map_archive_deletes_to_stable_conflicts(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    assignment = create_administrative_assignment(client, normal_user_token_headers)
    _, department, position = assignment
    cost_company = create_company(client, normal_user_token_headers, "DELETE-COST")
    cost_center = create_cost_center(
        client, normal_user_token_headers, str(cost_company["id"]), "DELETE-COST"
    ).json()
    created = onboard_employee(
        client,
        normal_user_token_headers,
        assignment,
        cost_center_id=cost_center["id"],
    )
    assert created.status_code == 201, created.text

    cases = [
        (
            f"{settings.API_V1_STR}/administrative/departments/{department['id']}",
            "ADMIN_ORG_DEPARTMENT_DELETE_PROTECTED",
        ),
        (
            f"{settings.API_V1_STR}/positions/{position['id']}",
            "POSITION_DELETE_PROTECTED",
        ),
        (
            f"{settings.API_V1_STR}/cost-centers/{cost_center['id']}",
            "COST_CENTER_DELETE_PROTECTED",
        ),
    ]
    for url, error_code in cases:
        protected = client.request(
            "DELETE",
            url,
            headers=normal_user_token_headers,
            json={"version": 1},
        )
        assert protected.status_code == 409, protected.text
        assert protected.json()["detail"]["code"] == error_code
