"""Consumer-view tests for archive current-view reads through the contract.

A downstream module reads companies, departments, positions, and cost centers
single and batch by internal identity, walks the current parent of the two
trees, and expands current descendants. The expansion is deterministic and
includes deactivated archives with their status.
"""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlmodel import Session

from app.contracts import (
    expand_cost_center_descendants,
    expand_department_descendants,
    get_company_view,
    get_company_views,
    get_cost_center_parent,
    get_cost_center_view,
    get_cost_center_views,
    get_department_parent,
    get_department_view,
    get_department_views,
    get_position_view,
    get_position_views,
)
from tests.contracts.helpers import (
    create_company,
    create_cost_center,
    create_department,
    create_position,
    deactivate_cost_center,
    deactivate_department,
)


def test_archive_single_reads_return_current_view_and_company_attribution(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    company = create_company(client, headers, "CTC-ARC")
    company_id = str(company["id"])
    parent_department = create_department(
        client, headers, company_id, "ARC-PARENT-DEPT"
    ).json()
    department = create_department(
        client, headers, company_id, "ARC-DEPT", parent_id=parent_department["id"]
    ).json()
    position = create_position(client, headers, company_id, "ARC-POS").json()
    parent_center = create_cost_center(
        client, headers, company_id, "ARC-PARENT-COST"
    ).json()
    cost_center = create_cost_center(
        client, headers, company_id, "ARC-COST", parent_id=parent_center["id"]
    ).json()

    with Session(company_engine) as session:
        company_view = get_company_view(
            session=session, company_id=uuid.UUID(company_id)
        )
        department_view = get_department_view(
            session=session, department_id=uuid.UUID(department["id"])
        )
        position_view = get_position_view(
            session=session, position_id=uuid.UUID(position["id"])
        )
        cost_center_view = get_cost_center_view(
            session=session, cost_center_id=uuid.UUID(cost_center["id"])
        )

    assert company_view is not None
    # A company is the attribution boundary itself and carries no company_id.
    assert company_view.model_dump() == {
        "id": uuid.UUID(company_id),
        "code": "CTC-ARC",
        "name": "远川科技",
        "is_active": True,
    }
    assert department_view is not None
    assert department_view.model_dump() == {
        "id": uuid.UUID(department["id"]),
        "company_id": uuid.UUID(company_id),
        "code": "ARC-DEPT",
        "name": "研发部",
        "parent_id": uuid.UUID(parent_department["id"]),
        "is_active": True,
    }
    assert position_view is not None
    assert position_view.model_dump() == {
        "id": uuid.UUID(position["id"]),
        "company_id": uuid.UUID(company_id),
        "code": "ARC-POS",
        "name": "产品负责人",
        "is_active": True,
    }
    assert cost_center_view is not None
    assert cost_center_view.model_dump() == {
        "id": uuid.UUID(cost_center["id"]),
        "company_id": uuid.UUID(company_id),
        "code": "ARC-COST",
        "name": "研发成本",
        "parent_id": uuid.UUID(parent_center["id"]),
        "is_active": True,
    }


def test_archive_batch_reads_follow_input_order_and_skip_unknown(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    company = create_company(client, headers, "CTC-BATCH-ARC")
    company_id = str(company["id"])
    department_one = create_department(
        client, headers, company_id, "ARC-BATCH-1"
    ).json()
    department_two = create_department(
        client, headers, company_id, "ARC-BATCH-2"
    ).json()
    unknown = uuid.uuid7()

    with Session(company_engine) as session:
        companies = get_company_views(
            session=session, company_ids=[uuid.UUID(company_id), unknown]
        )
        departments = get_department_views(
            session=session,
            department_ids=[
                uuid.UUID(department_one["id"]),
                unknown,
                uuid.UUID(department_two["id"]),
                uuid.UUID(department_one["id"]),
            ],
        )
        positions = get_position_views(session=session, position_ids=[unknown])
        cost_centers = get_cost_center_views(session=session, cost_center_ids=[unknown])

    assert list(companies) == [uuid.UUID(company_id)]
    assert companies[uuid.UUID(company_id)].code == "CTC-BATCH-ARC"
    assert list(departments) == [
        uuid.UUID(department_one["id"]),
        uuid.UUID(department_two["id"]),
    ]
    assert departments[uuid.UUID(department_one["id"])].code == "ARC-BATCH-1"
    assert departments[uuid.UUID(department_two["id"])].code == "ARC-BATCH-2"
    assert positions == {}
    assert cost_centers == {}


def test_department_single_read_of_unknown_identity_returns_none(
    company_engine: Engine,
) -> None:
    with Session(company_engine) as session:
        assert get_department_view(session=session, department_id=uuid.uuid7()) is None
        assert get_company_view(session=session, company_id=uuid.uuid7()) is None
        assert get_position_view(session=session, position_id=uuid.uuid7()) is None
        assert (
            get_cost_center_view(session=session, cost_center_id=uuid.uuid7()) is None
        )


def test_department_parent_read_walks_the_current_tree(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    company = create_company(client, headers, "CTC-PARENT")
    company_id = str(company["id"])
    root = create_department(client, headers, company_id, "P-ROOT").json()
    child = create_department(
        client, headers, company_id, "P-CHILD", parent_id=root["id"]
    ).json()
    grandchild = create_department(
        client, headers, company_id, "P-GRAND", parent_id=child["id"]
    ).json()

    with Session(company_engine) as session:
        parent_of_grandchild = get_department_parent(
            session=session, department_id=uuid.UUID(grandchild["id"])
        )
        parent_of_child = get_department_parent(
            session=session, department_id=uuid.UUID(child["id"])
        )
        parent_of_root = get_department_parent(
            session=session, department_id=uuid.UUID(root["id"])
        )

    assert parent_of_grandchild is not None
    assert parent_of_grandchild.id == uuid.UUID(child["id"])
    assert parent_of_child is not None
    assert parent_of_child.id == uuid.UUID(root["id"])
    # A top-level department has no current parent.
    assert parent_of_root is None

    deactivated = deactivate_department(client, headers, root)
    assert deactivated.status_code == 200, deactivated.text
    with Session(company_engine) as session:
        parent_after_deactivation = get_department_parent(
            session=session, department_id=uuid.UUID(child["id"])
        )

    # Existing references stay visible; the caller sees the deactivated state.
    assert parent_after_deactivation is not None
    assert parent_after_deactivation.id == uuid.UUID(root["id"])
    assert parent_after_deactivation.is_active is False


def test_department_descendants_expand_breadth_first_in_sibling_order(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    company = create_company(client, headers, "CTC-TREE")
    company_id = str(company["id"])
    root = create_department(client, headers, company_id, "R-1", sort_order=0).json()
    other_root = create_department(
        client, headers, company_id, "R-2", sort_order=1
    ).json()
    # Same explicit sort order falls back to natural code order: D-2 before
    # D-10; the later explicit sort order pushes D-1 behind both.
    child_two = create_department(
        client, headers, company_id, "D-2", parent_id=root["id"], sort_order=0
    ).json()
    child_ten = create_department(
        client, headers, company_id, "D-10", parent_id=root["id"], sort_order=0
    ).json()
    child_one = create_department(
        client, headers, company_id, "D-1", parent_id=root["id"], sort_order=1
    ).json()
    grandchild = create_department(
        client, headers, company_id, "D-2-1", parent_id=child_two["id"], sort_order=0
    ).json()

    with Session(company_engine) as session:
        expanded = expand_department_descendants(
            session=session, department_id=uuid.UUID(root["id"])
        )
        other_root_expanded = expand_department_descendants(
            session=session, department_id=uuid.UUID(other_root["id"])
        )
        leaf_expanded = expand_department_descendants(
            session=session, department_id=uuid.UUID(grandchild["id"])
        )
        missing_expanded = expand_department_descendants(
            session=session, department_id=uuid.uuid7()
        )

    assert [node.code for node in expanded] == ["D-2", "D-10", "D-1", "D-2-1"]
    assert expanded[0].parent_id == uuid.UUID(root["id"])
    assert expanded[3].parent_id == uuid.UUID(child_two["id"])
    assert other_root_expanded == []
    assert leaf_expanded == []
    assert missing_expanded == []

    deactivated = deactivate_department(client, headers, child_ten)
    assert deactivated.status_code == 200, deactivated.text
    with Session(company_engine) as session:
        after_deactivation = expand_department_descendants(
            session=session, department_id=uuid.UUID(root["id"])
        )

    # Deactivated archives remain part of the current tree with their status.
    assert [node.code for node in after_deactivation] == [
        "D-2",
        "D-10",
        "D-1",
        "D-2-1",
    ]
    deactivated_node = next(node for node in after_deactivation if node.code == "D-10")
    assert deactivated_node.is_active is False
    assert uuid.UUID(child_one["id"]) in {node.id for node in after_deactivation}


def test_cost_center_parent_and_descendants_mirror_department_semantics(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    company_engine: Engine,
) -> None:
    headers = normal_user_token_headers
    company = create_company(client, headers, "CTC-COST-TREE")
    company_id = str(company["id"])
    root = create_cost_center(client, headers, company_id, "C-1", sort_order=0).json()
    other_root = create_cost_center(
        client, headers, company_id, "C-2", sort_order=1
    ).json()
    child_two = create_cost_center(
        client, headers, company_id, "C-2-1", parent_id=root["id"], sort_order=0
    ).json()
    child_ten = create_cost_center(
        client, headers, company_id, "C-2-10", parent_id=root["id"], sort_order=0
    ).json()

    with Session(company_engine) as session:
        parent_of_child = get_cost_center_parent(
            session=session, cost_center_id=uuid.UUID(child_two["id"])
        )
        parent_of_root = get_cost_center_parent(
            session=session, cost_center_id=uuid.UUID(root["id"])
        )
        expanded = expand_cost_center_descendants(
            session=session, cost_center_id=uuid.UUID(root["id"])
        )
        other_root_expanded = expand_cost_center_descendants(
            session=session, cost_center_id=uuid.UUID(other_root["id"])
        )
        missing_expanded = expand_cost_center_descendants(
            session=session, cost_center_id=uuid.uuid7()
        )

    assert parent_of_child is not None
    assert parent_of_child.id == uuid.UUID(root["id"])
    assert parent_of_root is None
    assert [node.code for node in expanded] == ["C-2-1", "C-2-10"]
    assert other_root_expanded == []
    assert missing_expanded == []

    deactivated = deactivate_cost_center(client, headers, child_ten)
    assert deactivated.status_code == 200, deactivated.text
    with Session(company_engine) as session:
        after_deactivation = expand_cost_center_descendants(
            session=session, cost_center_id=uuid.UUID(root["id"])
        )

    assert [node.code for node in after_deactivation] == ["C-2-1", "C-2-10"]
    assert (
        next(node for node in after_deactivation if node.code == "C-2-10").is_active
        is False
    )
