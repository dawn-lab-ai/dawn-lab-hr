from fastapi.testclient import TestClient

from tests.api.routes.cost_centers.test_cost_centers import (
    COST_CENTERS_URL,
    create_cost_center,
)
from tests.api.routes.departments.test_departments import (
    DEPARTMENTS_URL,
    create_department,
)
from tests.api.routes.employees.test_employees import (
    EMPLOYEES_URL,
    create_administrative_assignment,
    onboard_employee,
)


def test_combined_filters_count_sort_and_paginate_on_the_server(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    administrative = create_administrative_assignment(
        client, headers, company_code="FILTER-ADMIN-A"
    )
    other_administrative = create_administrative_assignment(
        client, headers, company_code="FILTER-ADMIN-B"
    )
    company, root_department, _ = administrative
    other_company, _, _ = other_administrative
    child_department = create_department(
        client,
        headers,
        str(company["id"]),
        "FILTER-DEPT-CHILD",
        parent_id=str(root_department["id"]),
    ).json()
    cost_company = create_administrative_assignment(
        client, headers, company_code="FILTER-COST-C"
    )[0]
    root_cost_center = create_cost_center(
        client, headers, str(cost_company["id"]), "FILTER-COST-ROOT"
    ).json()
    child_cost_center = create_cost_center(
        client,
        headers,
        str(cost_company["id"]),
        "FILTER-COST-CHILD",
        parent_id=str(root_cost_center["id"]),
    ).json()
    grandchild_cost_center = create_cost_center(
        client,
        headers,
        str(cost_company["id"]),
        "FILTER-COST-GRANDCHILD",
        parent_id=str(child_cost_center["id"]),
    ).json()

    fixtures = [
        (administrative, "EMP-1", child_department, child_cost_center),
        (administrative, "EMP-02", root_department, child_cost_center),
        (administrative, "EMP-2", child_department, root_cost_center),
        (administrative, "EMP-10", child_department, grandchild_cost_center),
        (other_administrative, "EMP-0", child_department, child_cost_center),
    ]
    for assignment, code, department, cost_center in fixtures:
        if assignment is other_administrative:
            department = assignment[1]
        response = onboard_employee(
            client,
            headers,
            assignment,
            code=code,
            department_id=str(department["id"]),
            cost_center_id=str(cost_center["id"]),
        )
        assert response.status_code == 201, response.text
    unassigned = onboard_employee(
        client,
        headers,
        administrative,
        code="EMP-UNASSIGNED",
        department_id=str(child_department["id"]),
        cost_center_id=None,
    )
    assert unassigned.status_code == 201, unassigned.text

    dual_company = {
        "company_id": str(company["id"]),
        "cost_company_id": str(cost_company["id"]),
    }
    response = client.get(EMPLOYEES_URL, headers=headers, params=dual_company)
    assert response.status_code == 200, response.text
    assert response.json()["count"] == 4
    assert [row["code"] for row in response.json()["data"]] == [
        "EMP-1",
        "EMP-02",
        "EMP-2",
        "EMP-10",
    ]

    first_page = client.get(
        EMPLOYEES_URL,
        headers=headers,
        params={**dual_company, "skip": 0, "limit": 2},
    )
    second_page = client.get(
        EMPLOYEES_URL,
        headers=headers,
        params={**dual_company, "skip": 2, "limit": 2},
    )
    assert first_page.status_code == 200, first_page.text
    assert second_page.status_code == 200, second_page.text
    assert first_page.json()["count"] == second_page.json()["count"] == 4
    assert [row["code"] for row in first_page.json()["data"]] == [
        "EMP-1",
        "EMP-02",
    ]
    assert [row["code"] for row in second_page.json()["data"]] == [
        "EMP-2",
        "EMP-10",
    ]

    descending = client.get(
        EMPLOYEES_URL,
        headers=headers,
        params={**dual_company, "limit": 2, "sort_order": "desc"},
    )
    assert descending.status_code == 200, descending.text
    assert descending.json()["count"] == 4
    assert [row["code"] for row in descending.json()["data"]] == [
        "EMP-10",
        "EMP-2",
    ]

    department_current = client.get(
        EMPLOYEES_URL,
        headers=headers,
        params={
            **dual_company,
            "department_id": str(root_department["id"]),
            "department_scope": "current",
        },
    )
    assert department_current.status_code == 200, department_current.text
    assert [row["code"] for row in department_current.json()["data"]] == ["EMP-02"]

    cost_current = client.get(
        EMPLOYEES_URL,
        headers=headers,
        params={
            **dual_company,
            "cost_center_id": str(root_cost_center["id"]),
            "cost_center_scope": "current",
        },
    )
    assert cost_current.status_code == 200, cost_current.text
    assert [row["code"] for row in cost_current.json()["data"]] == ["EMP-2"]

    subtree = client.get(
        EMPLOYEES_URL,
        headers=headers,
        params={
            **dual_company,
            "department_id": str(child_department["id"]),
            "cost_center_id": str(root_cost_center["id"]),
        },
    )
    assert subtree.status_code == 200, subtree.text
    assert subtree.json()["count"] == 3
    assert [row["code"] for row in subtree.json()["data"]] == [
        "EMP-1",
        "EMP-2",
        "EMP-10",
    ]

    exact_combination = client.get(
        EMPLOYEES_URL,
        headers=headers,
        params={
            **dual_company,
            "department_id": str(child_department["id"]),
            "department_scope": "current",
            "cost_center_id": str(child_cost_center["id"]),
            "cost_center_scope": "current",
        },
    )
    assert exact_combination.status_code == 200, exact_combination.text
    assert exact_combination.json()["count"] == 1
    assert [row["code"] for row in exact_combination.json()["data"]] == ["EMP-1"]

    assert other_company["id"] != company["id"]
    assert cost_company["id"] != company["id"]


def test_employee_filter_query_validation(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    for params in [
        {"company_id": "not-a-uuid"},
        {"department_scope": "children"},
        {"cost_center_scope": "children"},
        {"skip": -1},
        {"limit": 0},
        {"limit": 101},
        {"sort_by": "name"},
        {"sort_order": "sideways"},
    ]:
        response = client.get(
            EMPLOYEES_URL, headers=normal_user_token_headers, params=params
        )
        assert response.status_code == 422, (params, response.text)


def test_subtree_filters_include_grandchildren_and_inactive_nodes(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    headers = normal_user_token_headers
    assignment = create_administrative_assignment(
        client, headers, company_code="FILTER-INACTIVE"
    )
    company, root_department, _ = assignment
    child_department = create_department(
        client,
        headers,
        str(company["id"]),
        "FILTER-INACTIVE-DEPT-CHILD",
        parent_id=str(root_department["id"]),
    ).json()
    grandchild_department = create_department(
        client,
        headers,
        str(company["id"]),
        "FILTER-INACTIVE-DEPT-GRANDCHILD",
        parent_id=str(child_department["id"]),
    ).json()
    root_cost_center = create_cost_center(
        client, headers, str(company["id"]), "FILTER-INACTIVE-COST-ROOT"
    ).json()
    child_cost_center = create_cost_center(
        client,
        headers,
        str(company["id"]),
        "FILTER-INACTIVE-COST-CHILD",
        parent_id=str(root_cost_center["id"]),
    ).json()

    for code, department, cost_center in [
        ("EMP-CHILD", child_department, root_cost_center),
        ("EMP-GRANDCHILD", grandchild_department, child_cost_center),
    ]:
        response = onboard_employee(
            client,
            headers,
            assignment,
            code=code,
            department_id=str(department["id"]),
            cost_center_id=str(cost_center["id"]),
        )
        assert response.status_code == 201, response.text

    for url, node in [
        (DEPARTMENTS_URL, root_department),
        (DEPARTMENTS_URL, child_department),
        (COST_CENTERS_URL, root_cost_center),
        (COST_CENTERS_URL, child_cost_center),
    ]:
        response = client.post(
            f"{url}{node['id']}/deactivate",
            headers=headers,
            json={"version": node["version"]},
        )
        assert response.status_code == 200, response.text

    for params in [
        {"department_id": str(root_department["id"])},
        {"cost_center_id": str(root_cost_center["id"])},
    ]:
        response = client.get(EMPLOYEES_URL, headers=headers, params=params)
        assert response.status_code == 200, response.text
        assert response.json()["count"] == 2
        assert [row["code"] for row in response.json()["data"]] == [
            "EMP-CHILD",
            "EMP-GRANDCHILD",
        ]
