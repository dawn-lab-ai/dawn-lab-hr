import uuid

from fastapi.testclient import TestClient

from app.core.config import settings
from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_company,
    create_cost_center,
)

COMPANIES_URL = f"{settings.API_V1_STR}/administrative/companies/"


def move_cost_center(
    client: TestClient,
    headers: dict[str, str],
    cost_center: dict[str, object],
    parent_id: str | None,
    *,
    version: int | None = None,
):
    return client.post(
        f"{COST_CENTERS_URL}{cost_center['id']}/parent",
        headers=headers,
        json={
            "parent_id": parent_id,
            "version": cost_center["version"] if version is None else version,
        },
    )


def test_move_preserves_subtree_identity_company_and_relative_structure(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    root = create_cost_center(
        client, normal_user_token_headers, company_id, "ROOT", name="原名称"
    ).json()
    child = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "CHILD",
        parent_id=root["id"],
    ).json()
    grandchild = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "GRANDCHILD",
        parent_id=child["id"],
    ).json()
    target = create_cost_center(
        client, normal_user_token_headers, company_id, "TARGET"
    ).json()

    moved_response = move_cost_center(
        client, normal_user_token_headers, root, target["id"]
    )
    assert moved_response.status_code == 200, moved_response.text
    moved = moved_response.json()
    assert moved == {**root, "parent_id": target["id"], "version": 2}
    assert (
        client.get(
            f"{COST_CENTERS_URL}{child['id']}", headers=normal_user_token_headers
        ).json()
        == child
    )
    assert (
        client.get(
            f"{COST_CENTERS_URL}{grandchild['id']}", headers=normal_user_token_headers
        ).json()
        == grandchild
    )

    rooted_response = move_cost_center(client, normal_user_token_headers, moved, None)
    assert rooted_response.status_code == 200, rooted_response.text
    rooted = rooted_response.json()
    assert rooted["parent_id"] is None
    assert rooted["company_id"] == company_id
    assert rooted["code"] == root["code"]
    assert rooted["name"] == root["name"]
    assert rooted["version"] == 3


def test_move_rejects_direct_indirect_cycles_cross_company_and_stale_version(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers, "TREE-A")
    other_company = create_company(client, normal_user_token_headers, "TREE-B")
    company_id = str(company["id"])
    root = create_cost_center(
        client, normal_user_token_headers, company_id, "ROOT"
    ).json()
    child = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "CHILD",
        parent_id=root["id"],
    ).json()
    grandchild = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "GRANDCHILD",
        parent_id=child["id"],
    ).json()
    target = create_cost_center(
        client, normal_user_token_headers, company_id, "TARGET"
    ).json()
    foreign = create_cost_center(
        client, normal_user_token_headers, str(other_company["id"]), "FOREIGN"
    ).json()

    for cost_center, proposed_parent in [
        (root, grandchild),
        (child, child),
        (child, grandchild),
    ]:
        response = move_cost_center(
            client, normal_user_token_headers, cost_center, proposed_parent["id"]
        )
        assert response.status_code == 409, response.text
        assert response.json()["detail"]["code"] == "COST_CENTER_CYCLE"

    mismatch = move_cost_center(client, normal_user_token_headers, root, foreign["id"])
    assert mismatch.status_code == 409, mismatch.text
    assert mismatch.json()["detail"]["code"] == ("COST_CENTER_COMPANY_MISMATCH")
    missing = move_cost_center(
        client, normal_user_token_headers, root, str(uuid.uuid7())
    )
    assert missing.status_code == 404, missing.text
    assert missing.json()["detail"]["code"] == ("COST_CENTER_PARENT_NOT_FOUND")

    moved = move_cost_center(client, normal_user_token_headers, root, target["id"])
    assert moved.status_code == 200, moved.text
    stale = move_cost_center(client, normal_user_token_headers, root, None, version=1)
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == ("COST_CENTER_VERSION_CONFLICT")
    assert (
        client.get(
            f"{COST_CENTERS_URL}{root['id']}", headers=normal_user_token_headers
        ).json()
        == moved.json()
    )


def test_deactivation_does_not_cascade_and_only_new_parents_require_active(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    parent = create_cost_center(
        client, normal_user_token_headers, company_id, "PARENT"
    ).json()
    child = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "CHILD",
        parent_id=parent["id"],
    ).json()
    other = create_cost_center(
        client, normal_user_token_headers, company_id, "OTHER"
    ).json()

    deactivated = client.post(
        f"{COST_CENTERS_URL}{parent['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json()["is_active"] is False
    assert deactivated.json()["version"] == 2
    stale_deactivate = client.post(
        f"{COST_CENTERS_URL}{parent['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert stale_deactivate.status_code == 409, stale_deactivate.text
    assert stale_deactivate.json()["detail"]["code"] == ("COST_CENTER_VERSION_CONFLICT")
    stale_reactivate = client.post(
        f"{COST_CENTERS_URL}{parent['id']}/reactivate",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert stale_reactivate.status_code == 409, stale_reactivate.text
    assert (
        client.get(
            f"{COST_CENTERS_URL}{child['id']}", headers=normal_user_token_headers
        ).json()["is_active"]
        is True
    )

    blocked_create = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "BLOCKED",
        parent_id=parent["id"],
    )
    assert blocked_create.status_code == 409, blocked_create.text
    assert blocked_create.json()["detail"]["code"] == ("COST_CENTER_PARENT_INACTIVE")
    blocked_move = move_cost_center(
        client, normal_user_token_headers, other, parent["id"]
    )
    assert blocked_move.status_code == 409, blocked_move.text
    assert blocked_move.json()["detail"]["code"] == ("COST_CENTER_PARENT_INACTIVE")

    edited = client.patch(
        f"{COST_CENTERS_URL}{child['id']}",
        headers=normal_user_token_headers,
        json={"note": None, "name": "保留停用父级", "sort_order": 4, "version": 1},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["parent_id"] == parent["id"]
    assert edited.json()["version"] == 2

    child_deactivated = client.post(
        f"{COST_CENTERS_URL}{child['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 2},
    )
    assert child_deactivated.status_code == 200, child_deactivated.text
    child_reactivated = client.post(
        f"{COST_CENTERS_URL}{child['id']}/reactivate",
        headers=normal_user_token_headers,
        json={"version": 3},
    )
    assert child_reactivated.status_code == 200, child_reactivated.text
    parent_reactivated = client.post(
        f"{COST_CENTERS_URL}{parent['id']}/reactivate",
        headers=normal_user_token_headers,
        json={"version": 2},
    )
    assert parent_reactivated.status_code == 200, parent_reactivated.text
    assert parent_reactivated.json()["version"] == 3
    assert (
        create_cost_center(
            client,
            normal_user_token_headers,
            company_id,
            "ALLOWED",
            parent_id=parent["id"],
        ).status_code
        == 201
    )


def test_inactive_company_blocks_new_graph_links_but_not_maintenance(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    parent = create_cost_center(
        client, normal_user_token_headers, company_id, "PARENT"
    ).json()
    cost_center = create_cost_center(
        client, normal_user_token_headers, company_id, "COST_CENTER"
    ).json()
    deactivated_company = client.post(
        f"{COMPANIES_URL}{company_id}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert deactivated_company.status_code == 200, deactivated_company.text

    blocked_create = create_cost_center(
        client, normal_user_token_headers, company_id, "BLOCKED"
    )
    assert blocked_create.status_code == 409, blocked_create.text
    assert blocked_create.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_INACTIVE"
    blocked_move = move_cost_center(
        client, normal_user_token_headers, cost_center, parent["id"]
    )
    assert blocked_move.status_code == 409, blocked_move.text
    assert blocked_move.json()["detail"]["code"] == "ADMIN_ORG_COMPANY_INACTIVE"

    edited = client.patch(
        f"{COST_CENTERS_URL}{cost_center['id']}",
        headers=normal_user_token_headers,
        json={"note": None, "name": "停用公司仍可维护", "sort_order": 2, "version": 1},
    )
    assert edited.status_code == 200, edited.text
    corrected = client.post(
        f"{COST_CENTERS_URL}{cost_center['id']}/code",
        headers=normal_user_token_headers,
        json={"code": "CORRECTED", "version": 2},
    )
    assert corrected.status_code == 200, corrected.text
    deactivated = client.post(
        f"{COST_CENTERS_URL}{cost_center['id']}/deactivate",
        headers=normal_user_token_headers,
        json={"version": 3},
    )
    assert deactivated.status_code == 200, deactivated.text
    reactivated = client.post(
        f"{COST_CENTERS_URL}{cost_center['id']}/reactivate",
        headers=normal_user_token_headers,
        json={"version": 4},
    )
    assert reactivated.status_code == 200, reactivated.text


def test_leaf_delete_requires_version_and_never_cascades_or_releases_codes(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    parent = create_cost_center(
        client, normal_user_token_headers, company_id, "OLD-CODE"
    ).json()
    child = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "CHILD",
        parent_id=parent["id"],
    ).json()
    corrected = client.post(
        f"{COST_CENTERS_URL}{parent['id']}/code",
        headers=normal_user_token_headers,
        json={"code": "CURRENT-CODE", "version": 1},
    ).json()

    protected = client.request(
        "DELETE",
        f"{COST_CENTERS_URL}{parent['id']}",
        headers=normal_user_token_headers,
        json={"version": 2},
    )
    assert protected.status_code == 409, protected.text
    assert protected.json()["detail"]["code"] == ("COST_CENTER_DELETE_PROTECTED")
    assert (
        client.get(
            f"{COST_CENTERS_URL}{child['id']}", headers=normal_user_token_headers
        ).json()
        == child
    )
    stale = client.request(
        "DELETE",
        f"{COST_CENTERS_URL}{parent['id']}",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == ("COST_CENTER_VERSION_CONFLICT")

    deleted_child = client.request(
        "DELETE",
        f"{COST_CENTERS_URL}{child['id']}",
        headers=normal_user_token_headers,
        json={"version": 1},
    )
    assert deleted_child.status_code == 204, deleted_child.text
    deleted_parent = client.request(
        "DELETE",
        f"{COST_CENTERS_URL}{parent['id']}",
        headers=normal_user_token_headers,
        json={"version": corrected["version"]},
    )
    assert deleted_parent.status_code == 204, deleted_parent.text
    for historical_code in ["OLD-CODE", "CURRENT-CODE", "CHILD"]:
        reused = create_cost_center(
            client, normal_user_token_headers, company_id, historical_code.lower()
        )
        assert reused.status_code == 409, reused.text
        assert reused.json()["detail"]["code"] == ("COST_CENTER_CODE_CONFLICT")
