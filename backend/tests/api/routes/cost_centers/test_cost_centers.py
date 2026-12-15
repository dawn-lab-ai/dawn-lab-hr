import uuid

from fastapi.testclient import TestClient
from httpx import Response

from app.core.config import settings

COMPANIES_URL = f"{settings.API_V1_STR}/administrative/companies/"
COST_CENTERS_URL = f"{settings.API_V1_STR}/cost-centers/"


def create_company(
    client: TestClient, headers: dict[str, str], code: str = "YC-DEPT"
) -> dict[str, object]:
    response = client.post(
        COMPANIES_URL,
        headers=headers,
        json={"code": code, "name": "远川科技"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_cost_center(
    client: TestClient,
    headers: dict[str, str],
    company_id: str,
    code: object,
    *,
    name: str = "研发成本",
    parent_id: str | None = None,
    sort_order: int = 0,
    note: str | None = None,
) -> Response:
    return client.post(
        COST_CENTERS_URL,
        headers=headers,
        json={
            "company_id": company_id,
            "code": code,
            "name": name,
            "parent_id": parent_id,
            "sort_order": sort_order,
            "note": note,
        },
    )


def test_create_multiple_roots_and_deep_tree_in_deterministic_dfs_order(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])

    later_root = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "ROOT-2",
        name="研发中心",
        sort_order=1,
    )
    assert later_root.status_code == 201, later_root.text
    root = later_root.json()
    assert uuid.UUID(root["id"]).version == 7
    assert root == {
        "id": root["id"],
        "company_id": company_id,
        "code": "ROOT-2",
        "name": "研发中心",
        "parent_id": None,
        "manager_id": None,
        "manager": None,
        "sort_order": 1,
        "note": None,
        "is_active": True,
        "version": 1,
    }
    first_root = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "ROOT-10",
        name="行政中心",
        sort_order=0,
    ).json()
    child_2 = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "D-2",
        parent_id=root["id"],
    ).json()
    child_02 = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "D-02",
        parent_id=root["id"],
    ).json()
    child_10 = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "D-10",
        parent_id=root["id"],
    ).json()
    grandchild = create_cost_center(
        client,
        normal_user_token_headers,
        company_id,
        "D-2-1",
        parent_id=child_2["id"],
        sort_order=-1,
    ).json()

    response = client.get(
        COST_CENTERS_URL,
        headers=normal_user_token_headers,
        params={"company_id": company_id},
    )

    assert response.status_code == 200, response.text
    assert response.json() == {
        "data": [
            first_root,
            root,
            child_02,
            child_2,
            grandchild,
            child_10,
        ],
        "count": 6,
    }


def test_list_requires_company_id(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    response = client.get(COST_CENTERS_URL, headers=normal_user_token_headers)
    assert response.status_code == 422, response.text


def test_deep_tree_and_full_natural_sibling_order(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    company = create_company(client, normal_user_token_headers)
    company_id = str(company["id"])
    parent_id: str | None = None
    deep_ids: list[str] = []
    for depth in range(40):
        response = create_cost_center(
            client,
            normal_user_token_headers,
            company_id,
            f"DEEP-{depth:03d}",
            parent_id=parent_id,
        )
        assert response.status_code == 201, response.text
        parent_id = response.json()["id"]
        deep_ids.append(parent_id)

    sort_parent = create_cost_center(
        client, normal_user_token_headers, company_id, "SORT-PARENT"
    ).json()
    for code in ["CO-2", "CO-10", "CO-1", "CO-02", "CO-001", "CO-２", "CO-A"]:
        response = create_cost_center(
            client,
            normal_user_token_headers,
            company_id,
            code,
            parent_id=sort_parent["id"],
        )
        assert response.status_code == 201, response.text

    listed = client.get(
        COST_CENTERS_URL,
        headers=normal_user_token_headers,
        params={"company_id": company_id},
    )
    assert listed.status_code == 200, listed.text
    data = listed.json()["data"]
    assert listed.json()["count"] == 48
    assert [item["id"] for item in data[:40]] == deep_ids
    sort_parent_index = next(
        index for index, item in enumerate(data) if item["id"] == sort_parent["id"]
    )
    assert [
        item["code"] for item in data[sort_parent_index + 1 : sort_parent_index + 8]
    ] == ["CO-001", "CO-1", "CO-02", "CO-2", "CO-10", "CO-A", "CO-２"]
