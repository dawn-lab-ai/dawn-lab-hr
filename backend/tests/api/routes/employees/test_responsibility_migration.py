import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from tests.api.routes.employees.test_employee_migration import (
    insert_base_archives,
    insert_employee,
)


def test_manager_composite_foreign_keys_and_employee_delete_restrictions(
    company_engine: Engine,
) -> None:
    employee_a = uuid.uuid7()
    employee_b = uuid.uuid7()
    with company_engine.begin() as connection:
        ids = insert_base_archives(connection)
        insert_employee(
            connection,
            employee_id=employee_a,
            company_id=ids["company_a"],
            department_id=ids["department_a"],
            position_id=ids["position_a"],
            code="MANAGER-A",
        )
        insert_employee(
            connection,
            employee_id=employee_b,
            company_id=ids["company_b"],
            department_id=ids["department_b"],
            position_id=ids["position_b"],
            code="MANAGER-B",
        )
        connection.execute(
            text("UPDATE department SET manager_id = :manager_id WHERE id = :id"),
            {"manager_id": employee_a, "id": ids["department_a"]},
        )
        connection.execute(
            text("UPDATE cost_center SET manager_id = :manager_id WHERE id = :id"),
            {"manager_id": employee_b, "id": ids["cost_root_b"]},
        )

        for table, owner_id, manager_id, constraint in [
            (
                "department",
                ids["department_a"],
                employee_b,
                "department_manager_company_fk",
            ),
            (
                "cost_center",
                ids["cost_root_b"],
                employee_a,
                "cost_center_manager_company_fk",
            ),
        ]:
            with pytest.raises(IntegrityError) as mismatch:
                with connection.begin_nested():
                    connection.execute(
                        text(
                            f"UPDATE {table} SET manager_id = :manager_id "
                            "WHERE id = :id"
                        ),
                        {"manager_id": manager_id, "id": owner_id},
                    )
            assert mismatch.value.orig.diag.constraint_name == constraint

        for employee_id, constraint in [
            (employee_a, "department_manager_company_fk"),
            (employee_b, "cost_center_manager_company_fk"),
        ]:
            with pytest.raises(IntegrityError) as protected_delete:
                with connection.begin_nested():
                    connection.execute(
                        text("DELETE FROM employee WHERE id = :id"),
                        {"id": employee_id},
                    )
            assert protected_delete.value.orig.diag.constraint_name == constraint

        assert (
            connection.execute(
                text("SELECT manager_id FROM department WHERE id = :id"),
                {"id": ids["department_a"]},
            ).scalar_one()
            == employee_a
        )
        assert (
            connection.execute(
                text("SELECT manager_id FROM cost_center WHERE id = :id"),
                {"id": ids["cost_root_b"]},
            ).scalar_one()
            == employee_b
        )
