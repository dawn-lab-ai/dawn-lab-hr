"""Isolated PostgreSQL verification of the physical deletion database guards.

These tests drive a dedicated disposable database created from the ``postgres``
admin database (never the development database) and verify the structural
delete guarantees that cannot be bypassed through the public API:

- every archive and employee foreign key is RESTRICT (no cascade, no set null)
- termination snapshots, cross-company cost references, direct children, and
  manager links keep blocking physical deletion at the database level
- business code reservations survive physical deletion and keep their keys
  permanently occupied
"""

import itertools
import secrets
import uuid
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine, make_url

from app.core.config import settings

BACKEND_DIR = Path(__file__).resolve().parents[3]

RESTRICT_FKS = {
    "employee": {
        "employee_company_id_fkey",
        "employee_department_company_fk",
        "employee_position_company_fk",
        "employee_supervisor_id_fkey",
        "employee_cost_center_id_fkey",
    },
    "department": {
        "department_company_id_fkey",
        "department_parent_company_fk",
        "department_manager_company_fk",
    },
    "position": {"position_company_id_fkey"},
    "cost_center": {
        "cost_center_company_id_fkey",
        "cost_center_parent_company_fk",
        "cost_center_manager_company_fk",
    },
}


@pytest.fixture()
def deletion_engine() -> Generator[Engine]:
    """Run the full migration chain on a disposable per-test database."""
    admin_url = make_url(str(settings.DATABASE_URL)).set(database="postgres")
    database_name = f"deletion_constraints_{secrets.token_hex(6)}"
    assert database_name != make_url(str(settings.DATABASE_URL)).database

    admin_engine = create_engine(admin_url)
    with admin_engine.connect() as connection:
        connection.execution_options(isolation_level="AUTOCOMMIT")
        connection.execute(text(f'CREATE DATABASE "{database_name}"'))

    target_url = admin_url.set(database=database_name)
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "app" / "alembic"))
    config.set_main_option(
        "test_database_url", target_url.render_as_string(hide_password=False)
    )
    command.upgrade(config, "head")
    engine = create_engine(target_url)

    try:
        yield engine
    finally:
        engine.dispose()
        with admin_engine.connect() as connection:
            connection.execution_options(isolation_level="AUTOCOMMIT")
            connection.execute(
                text(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)')
            )
        admin_engine.dispose()


def _foreign_keys(engine: Engine, table: str) -> dict[str, dict[str, object]]:
    return {fk["name"]: fk for fk in inspect(engine).get_foreign_keys(table)}


def _ondelete(foreign_key: dict[str, object]) -> object:
    options = foreign_key.get("options") or {}
    return options.get("ondelete") if isinstance(options, dict) else None


def _code_seq() -> "itertools.count[int]":
    return itertools.count(1)


def test_all_deletion_relevant_foreign_keys_restrict_their_targets(
    deletion_engine: Engine,
) -> None:
    for table, expected_names in RESTRICT_FKS.items():
        foreign_keys = _foreign_keys(deletion_engine, table)
        for name in expected_names:
            assert name in foreign_keys, f"{table}.{name} is missing"
            action = _ondelete(foreign_keys[name])
            assert action == "RESTRICT", (
                f"{table}.{name} must be RESTRICT, got {action!r}"
            )

    # No deletion-relevant foreign key may cascade or null targets out.
    for table in RESTRICT_FKS:
        for name, foreign_key in _foreign_keys(deletion_engine, table).items():
            if name in RESTRICT_FKS[table]:
                continue
            assert _ondelete(foreign_key) in {None, "RESTRICT", "NO ACTION"}, (
                f"{table}.{name} must not cascade or null ({_ondelete(foreign_key)!r})"
            )


def test_snapshot_cross_company_and_child_references_block_deletion(
    deletion_engine: Engine,
) -> None:
    home_company_id = uuid.uuid7()
    foreign_company_id = uuid.uuid7()
    department_id = uuid.uuid7()
    position_id = uuid.uuid7()
    parent_center_id = uuid.uuid7()
    child_center_id = uuid.uuid7()
    employee_id = uuid.uuid7()

    with deletion_engine.begin() as connection:
        for company_id, code in [
            (home_company_id, "HOME"),
            (foreign_company_id, "FOREIGN"),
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
                    "INSERT INTO company_code_reservation (code_key) VALUES (:key)"
                ),
                {"key": code.casefold()},
            )
        connection.execute(
            text(
                "INSERT INTO department (id, company_id, code, code_key, name, "
                "sort_order, is_active) "
                "VALUES (:id, :company_id, 'DEPT', 'dept', '研发部', 0, true)"
            ),
            {"id": department_id, "company_id": home_company_id},
        )
        connection.execute(
            text(
                "INSERT INTO position (id, company_id, code, code_key, name, "
                "is_active) VALUES (:id, :company_id, 'POS', 'pos', '职位', true)"
            ),
            {"id": position_id, "company_id": home_company_id},
        )
        # A parent cost center in the foreign company with its own child:
        # the employee below references the middle node cross-company.
        sequence = _code_seq()
        for center_id, parent_id in [
            (parent_center_id, None),
            (child_center_id, parent_center_id),
        ]:
            connection.execute(
                text(
                    "INSERT INTO cost_center (id, company_id, code, code_key, "
                    "name, parent_id, sort_order, is_active) "
                    "VALUES (:id, :company_id, :code, :key, '成本中心', "
                    ":parent_id, 0, true)"
                ),
                {
                    "id": center_id,
                    "company_id": foreign_company_id,
                    "code": (code := f"CC-{next(sequence):03d}"),
                    "key": code.casefold(),
                    "parent_id": parent_id,
                },
            )
        connection.execute(
            text(
                "INSERT INTO employee (id, code, code_key, name, status, "
                "hire_date, termination_date, company_id, department_id, "
                "position_id, supervisor_id, cost_center_id) "
                "VALUES (:id, 'EMP', 'emp', '林岚', 'terminated', DATE '2026-01-01', "
                "DATE '2026-01-02', :company_id, :department_id, :position_id, "
                "NULL, :cost_center_id)"
            ),
            {
                "id": employee_id,
                "company_id": home_company_id,
                "department_id": department_id,
                "position_id": position_id,
                "cost_center_id": parent_center_id,
            },
        )
        connection.execute(
            text(
                "INSERT INTO employee_code_reservation (code_key) VALUES ('emp')"
            )
        )

        # The terminated employee's frozen snapshot protects every target it
        # references, including the cross-company middle cost node.
        for statement, params, table in [
            ("DELETE FROM company WHERE id = :id", {"id": home_company_id}, "home company"),
            ("DELETE FROM company WHERE id = :id", {"id": foreign_company_id}, "foreign company"),
            ("DELETE FROM department WHERE id = :id", {"id": department_id}, "department"),
            ("DELETE FROM position WHERE id = :id", {"id": position_id}, "position"),
            (
                "DELETE FROM cost_center WHERE id = :id",
                {"id": parent_center_id},
                "middle cost center",
            ),
        ]:
            with pytest.raises(Exception) as blocked:
                with connection.begin_nested():
                    connection.execute(text(statement), params)
            assert blocked.value.orig.sqlstate in {"23503", "23001"}, (
                f"deleting {table} should be restricted by the snapshot reference"
            )

        # The employee itself has no inbound references and is deletable.
        connection.execute(
            text("DELETE FROM employee WHERE id = :id"), {"id": employee_id}
        )

        # Its deletion released exactly its own outbound references.
        connection.execute(
            text("DELETE FROM cost_center WHERE id = :id"),
            {"id": child_center_id},
        )
        connection.execute(
            text("DELETE FROM cost_center WHERE id = :id"),
            {"id": parent_center_id},
        )
        connection.execute(
            text("DELETE FROM position WHERE id = :id"), {"id": position_id}
        )
        connection.execute(
            text("DELETE FROM department WHERE id = :id"), {"id": department_id}
        )
        connection.execute(
            text("DELETE FROM company WHERE id = :id"), {"id": home_company_id}
        )
        connection.execute(
            text("DELETE FROM company WHERE id = :id"), {"id": foreign_company_id}
        )

    with deletion_engine.connect() as connection:
        reservations = connection.execute(
            text("SELECT code_key FROM company_code_reservation")
        ).scalars().all()
        employee_reservations = connection.execute(
            text("SELECT code_key FROM employee_code_reservation")
        ).scalars().all()
    assert set(reservations) == {"home", "foreign"}
    assert employee_reservations == ["emp"]


def test_direct_children_block_parent_deletion_at_database_level(
    deletion_engine: Engine,
) -> None:
    company_id = uuid.uuid7()
    parent_department_id = uuid.uuid7()
    child_department_id = uuid.uuid7()
    parent_center_id = uuid.uuid7()
    child_center_id = uuid.uuid7()

    with deletion_engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO company (id, code, code_key, name, is_active) "
                "VALUES (:id, 'TREE', 'tree', '远川科技', true)"
            ),
            {"id": company_id},
        )
        sequence = _code_seq()
        for department_id, parent_id in [
            (parent_department_id, None),
            (child_department_id, parent_department_id),
        ]:
            connection.execute(
                text(
                    "INSERT INTO department (id, company_id, code, code_key, name, "
                    "parent_id, sort_order, is_active) "
                    "VALUES (:id, :company_id, :code, :key, '研发部', :parent_id, 0, true)"
                ),
                {
                    "id": department_id,
                    "company_id": company_id,
                    "code": (code := f"DEPT-{next(sequence):03d}"),
                    "key": code.casefold(),
                    "parent_id": parent_id,
                },
            )
        for center_id, parent_id in [
            (parent_center_id, None),
            (child_center_id, parent_center_id),
        ]:
            connection.execute(
                text(
                    "INSERT INTO cost_center (id, company_id, code, code_key, name, "
                    "parent_id, sort_order, is_active) "
                    "VALUES (:id, :company_id, :code, :key, '成本中心', :parent_id, 0, true)"
                ),
                {
                    "id": center_id,
                    "company_id": company_id,
                    "code": (code := f"CC-{next(sequence):03d}"),
                    "key": code.casefold(),
                    "parent_id": parent_id,
                },
            )

        for statement, params, table in [
            (
                "DELETE FROM department WHERE id = :id",
                {"id": parent_department_id},
                "parent department",
            ),
            (
                "DELETE FROM cost_center WHERE id = :id",
                {"id": parent_center_id},
                "parent cost center",
            ),
        ]:
            with pytest.raises(Exception) as blocked:
                with connection.begin_nested():
                    connection.execute(text(statement), params)
            assert blocked.value.orig.sqlstate in {"23503", "23001"}, (
                f"deleting {table} should be restricted by its direct child"
            )

        connection.execute(
            text("DELETE FROM department WHERE id = :id"), {"id": child_department_id}
        )
        connection.execute(
            text("DELETE FROM cost_center WHERE id = :id"), {"id": child_center_id}
        )
        connection.execute(
            text("DELETE FROM department WHERE id = :id"),
            {"id": parent_department_id},
        )
        connection.execute(
            text("DELETE FROM cost_center WHERE id = :id"), {"id": parent_center_id}
        )


def test_manager_and_report_references_block_employee_deletion(
    deletion_engine: Engine,
) -> None:
    company_id = uuid.uuid7()
    department_id = uuid.uuid7()
    position_id = uuid.uuid7()
    cost_center_id = uuid.uuid7()
    manager_id = uuid.uuid7()
    report_id = uuid.uuid7()

    with deletion_engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO company (id, code, code_key, name, is_active) "
                "VALUES (:id, 'MGR', 'mgr', '远川科技', true)"
            ),
            {"id": company_id},
        )
        connection.execute(
            text(
                "INSERT INTO department (id, company_id, code, code_key, name, "
                "sort_order, is_active) "
                "VALUES (:id, :company_id, 'DEPT', 'dept', '研发部', 0, true)"
            ),
            {"id": department_id, "company_id": company_id},
        )
        connection.execute(
            text(
                "INSERT INTO position (id, company_id, code, code_key, name, "
                "is_active) VALUES (:id, :company_id, 'POS', 'pos', '职位', true)"
            ),
            {"id": position_id, "company_id": company_id},
        )
        connection.execute(
            text(
                "INSERT INTO cost_center (id, company_id, code, code_key, name, "
                "sort_order, is_active) "
                "VALUES (:id, :company_id, 'CC', 'cc', '成本中心', 0, true)"
            ),
            {"id": cost_center_id, "company_id": company_id},
        )
        sequence = _code_seq()
        for employee_id in [manager_id, report_id]:
            connection.execute(
                text(
                    "INSERT INTO employee (id, code, code_key, name, status, "
                    "hire_date, company_id, department_id, position_id, "
                    "supervisor_id, cost_center_id) "
                    "VALUES (:id, :code, :key, '林岚', 'active', DATE '2026-01-01', "
                    ":company_id, :department_id, :position_id, NULL, NULL)"
                ),
                {
                    "id": employee_id,
                    "code": (code := f"EMP-{next(sequence):03d}"),
                    "key": code.casefold(),
                    "company_id": company_id,
                    "department_id": department_id,
                    "position_id": position_id,
                },
            )
        connection.execute(
            text(
                "UPDATE employee SET supervisor_id = :manager_id WHERE id = :report_id"
            ),
            {"manager_id": manager_id, "report_id": report_id},
        )
        connection.execute(
            text(
                "UPDATE department SET manager_id = :manager_id WHERE id = :department_id"
            ),
            {"manager_id": manager_id, "department_id": department_id},
        )
        connection.execute(
            text(
                "UPDATE cost_center SET manager_id = :manager_id WHERE id = :cost_center_id"
            ),
            {"manager_id": manager_id, "cost_center_id": cost_center_id},
        )

        # The manager holds inbound references from the report's supervisor
        # link and both manager assignments, so it cannot be deleted.
        with pytest.raises(Exception) as blocked:
            with connection.begin_nested():
                connection.execute(
                    text("DELETE FROM employee WHERE id = :id"), {"id": manager_id}
                )
        assert blocked.value.orig.sqlstate in {"23503", "23001"}, (
            "deleting the manager employee should be restricted by inbound references"
        )

        # The report's supervisor link is its own outbound reference: the
        # report is deletable, which is exactly the miscreated-employee rule.
        connection.execute(
            text("DELETE FROM employee WHERE id = :id"), {"id": report_id}
        )
        # Manager assignments still protect the manager employee.
        with pytest.raises(Exception) as still_blocked:
            with connection.begin_nested():
                connection.execute(
                    text("DELETE FROM employee WHERE id = :id"), {"id": manager_id}
                )
        assert still_blocked.value.orig.sqlstate in {"23503", "23001"}, (
            "deleting the manager employee should be restricted by manager duties"
        )

        connection.execute(
            text("UPDATE department SET manager_id = NULL WHERE id = :department_id"),
            {"department_id": department_id},
        )
        connection.execute(
            text(
                "UPDATE cost_center SET manager_id = NULL WHERE id = :cost_center_id"
            ),
            {"cost_center_id": cost_center_id},
        )
        connection.execute(
            text("DELETE FROM employee WHERE id = :id"), {"id": manager_id}
        )


def test_business_code_reservations_survive_physical_deletion(
    deletion_engine: Engine,
) -> None:
    company_id = uuid.uuid7()
    department_id = uuid.uuid7()
    position_id = uuid.uuid7()
    cost_center_id = uuid.uuid7()
    employee_id = uuid.uuid7()

    with deletion_engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO company (id, code, code_key, name, is_active) "
                "VALUES (:id, 'RES', 'res', '远川科技', true)"
            ),
            {"id": company_id},
        )
        connection.execute(
            text(
                "INSERT INTO department (id, company_id, code, code_key, name, "
                "sort_order, is_active) "
                "VALUES (:id, :company_id, 'DEPT', 'dept', '研发部', 0, true)"
            ),
            {"id": department_id, "company_id": company_id},
        )
        connection.execute(
            text(
                "INSERT INTO position (id, company_id, code, code_key, name, "
                "is_active) VALUES (:id, :company_id, 'POS', 'pos', '职位', true)"
            ),
            {"id": position_id, "company_id": company_id},
        )
        connection.execute(
            text(
                "INSERT INTO cost_center (id, company_id, code, code_key, name, "
                "sort_order, is_active) "
                "VALUES (:id, :company_id, 'CC', 'cc', '成本中心', 0, true)"
            ),
            {"id": cost_center_id, "company_id": company_id},
        )
        connection.execute(
            text(
                "INSERT INTO employee (id, code, code_key, name, status, hire_date, "
                "company_id, department_id, position_id, supervisor_id, cost_center_id) "
                "VALUES (:id, 'EMP', 'emp', '林岚', 'active', DATE '2026-01-01', "
                ":company_id, :department_id, :position_id, NULL, :cost_center_id)"
            ),
            {
                "id": employee_id,
                "company_id": company_id,
                "department_id": department_id,
                "position_id": position_id,
                "cost_center_id": cost_center_id,
            },
        )
        # Permanent allocations: company- and group-wide keys.
        connection.execute(
            text(
                "INSERT INTO company_code_reservation (code_key) VALUES ('res')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO department_code_reservation (company_id, code_key) "
                "VALUES (:company_id, 'dept')"
            ),
            {"company_id": company_id},
        )
        connection.execute(
            text(
                "INSERT INTO position_code_reservation (company_id, code_key) "
                "VALUES (:company_id, 'pos')"
            ),
            {"company_id": company_id},
        )
        connection.execute(
            text(
                "INSERT INTO cost_center_code_reservation (company_id, code_key) "
                "VALUES (:company_id, 'cc')"
            ),
            {"company_id": company_id},
        )
        connection.execute(
            text("INSERT INTO employee_code_reservation (code_key) VALUES ('emp')")
        )

        connection.execute(
            text("DELETE FROM employee WHERE id = :id"), {"id": employee_id}
        )
        connection.execute(
            text("DELETE FROM cost_center WHERE id = :id"), {"id": cost_center_id}
        )
        connection.execute(
            text("DELETE FROM position WHERE id = :id"), {"id": position_id}
        )
        connection.execute(
            text("DELETE FROM department WHERE id = :id"), {"id": department_id}
        )
        connection.execute(
            text("DELETE FROM company WHERE id = :id"), {"id": company_id}
        )

        # Every allocation outlives its archive; the keys stay occupied.
        with pytest.raises(Exception) as company_key:
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO company_code_reservation (code_key) "
                        "VALUES ('res')"
                    )
                )
        assert company_key.value.orig.sqlstate == "23505"
        with pytest.raises(Exception) as department_key:
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO department_code_reservation "
                        "(company_id, code_key) VALUES (:company_id, 'dept')"
                    ),
                    {"company_id": company_id},
                )
        assert department_key.value.orig.sqlstate == "23505"
        with pytest.raises(Exception) as position_key:
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO position_code_reservation "
                        "(company_id, code_key) VALUES (:company_id, 'pos')"
                    ),
                    {"company_id": company_id},
                )
        assert position_key.value.orig.sqlstate == "23505"
        with pytest.raises(Exception) as cost_center_key:
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO cost_center_code_reservation "
                        "(company_id, code_key) VALUES (:company_id, 'cc')"
                    ),
                    {"company_id": company_id},
                )
        assert cost_center_key.value.orig.sqlstate == "23505"
        with pytest.raises(Exception) as employee_key:
            with connection.begin_nested():
                connection.execute(
                    text(
                        "INSERT INTO employee_code_reservation (code_key) "
                        "VALUES ('emp')"
                    )
                )
        assert employee_key.value.orig.sqlstate == "23505"
