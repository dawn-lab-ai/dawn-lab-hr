import { expect, type Page, test } from "@playwright/test"
import {
  AdministrativeService,
  CostCentersService,
  type EmployeeCreate,
  EmployeesService,
  PositionsService,
} from "../src/client"
import { client } from "../src/client/client.gen"
import en from "../src/locales/en.json" with { type: "json" }
import zhCN from "../src/locales/zh-CN.json" with { type: "json" }
import { randomUserCode } from "./utils/random.ts"

test.use({ locale: "en-US" })

const apiUrl = process.env.VITE_API_URL ?? "http://localhost:8000"

async function bootstrap(page: Page) {
  await page.goto("/")
  await expect(page.getByTestId("header-brand")).toBeVisible()
  const token = await page.evaluate(() => localStorage.getItem("access_token"))
  expect(token).toBeTruthy()
  client.setConfig({ baseURL: apiUrl, auth: () => token ?? "" })
}

async function createCompany(code: string, name: string) {
  return (await AdministrativeService.createCompany({ body: { code, name } }))
    .data
}

async function onboardEmployee(body: EmployeeCreate) {
  return (await EmployeesService.onboardEmployee({ body })).data
}

async function selectOption(page: Page, triggerTestId: string, name: string) {
  await page.getByTestId(triggerTestId).click()
  await page.getByRole("option", { name, exact: true }).click()
}

for (const resource of ["department", "cost-center"] as const) {
  test(`${resource} manager assign, replace, clear, cancel, conflicts, and refresh`, async ({
    page,
  }) => {
    test.setTimeout(120_000)
    const isDepartment = resource === "department"
    const testPrefix = resource
    await bootstrap(page)

    const company = await createCompany(
      `MGR-${resource}-${randomUserCode()}`,
      "Yuanchuan Technology",
    )
    const department = (
      await AdministrativeService.createDepartment({
        body: {
          company_id: company.id,
          code: `MGR-D-${randomUserCode()}`,
          name: "People Operations",
          parent_id: null,
          sort_order: 0,
        },
      })
    ).data
    const position = (
      await PositionsService.createPosition({
        body: {
          company_id: company.id,
          code: `MGR-P-${randomUserCode()}`,
          name: "HR Specialist",
        },
      })
    ).data
    const otherDepartment = (
      await AdministrativeService.createDepartment({
        body: {
          company_id: company.id,
          code: `MGR-D2-${randomUserCode()}`,
          name: "Engineering",
          parent_id: null,
          sort_order: 0,
        },
      })
    ).data
    const independentCostCompany = await createCompany(
      `MGR-IC-${randomUserCode()}`,
      "Xinglan Manufacturing",
    )
    const independentCost = (
      await CostCentersService.createCostCenter({
        body: {
          company_id: independentCostCompany.id,
          code: `MGR-IC-${randomUserCode()}`,
          name: "Independent Employee Cost",
          parent_id: null,
          sort_order: 0,
        },
      })
    ).data
    const owner = isDepartment
      ? department
      : (
          await CostCentersService.createCostCenter({
            body: {
              company_id: company.id,
              code: `MGR-CC-${randomUserCode()}`,
              name: "Operations Cost",
              parent_id: null,
              sort_order: 0,
            },
          })
        ).data

    const employeeBody = {
      name: "Duplicate Manager",
      gender: null,
      hire_date: "2026-01-01",
      company_id: company.id,
      department_id: otherDepartment.id,
      position_id: position.id,
      supervisor_id: null,
      cost_center_id: independentCost.id,
    }
    const first = await onboardEmployee({
      ...employeeBody,
      code: `MGR-E1-${randomUserCode()}`,
      status: "probation",
    })
    const second = await onboardEmployee({
      ...employeeBody,
      code: `MGR-E2-${randomUserCode()}`,
      department_id: department.id,
      status: "active",
    })

    const readOwner = async () => {
      if (isDepartment) {
        return (
          await AdministrativeService.readDepartment({
            path: { department_id: owner.id },
          })
        ).data
      }
      return (
        await CostCentersService.readCostCenter({
          path: { cost_center_id: owner.id },
        })
      ).data
    }
    const setManager = async (managerId: string | null, version: number) => {
      if (isDepartment) {
        await AdministrativeService.setDepartmentManager({
          path: { department_id: owner.id },
          body: { manager_id: managerId, version },
        })
      } else {
        await CostCentersService.setCostCenterManager({
          path: { cost_center_id: owner.id },
          body: { manager_id: managerId, version },
        })
      }
    }

    const route = isDepartment ? "/administrative" : "/cost-centers"
    await page.goto(`${route}?company=${company.id}`)
    await expect(
      page.getByTestId(
        isDepartment ? "departments-ready" : "cost-centers-ready",
      ),
    ).toBeVisible()
    const itemTestId = isDepartment ? "department-item" : "cost-center-item"
    const codeAttribute = isDepartment
      ? "data-department-code"
      : "data-cost-center-code"
    const node = page.locator(
      `[data-testid="${itemTestId}"][${codeAttribute}="${owner.code}"]`,
    )
    const managerSummary = node.getByTestId(`${testPrefix}-manager`)
    const messages = isDepartment
      ? en.administrative.departments.manager
      : en.costCenters.manager
    const chineseMessages = isDepartment
      ? zhCN.administrative.departments.manager
      : zhCN.costCenters.manager
    const versionConflict = isDepartment
      ? en.errors.ADMIN_ORG_DEPARTMENT_VERSION_CONFLICT
      : en.errors.COST_CENTER_VERSION_CONFLICT
    const chineseVersionConflict = isDepartment
      ? zhCN.errors.ADMIN_ORG_DEPARTMENT_VERSION_CONFLICT
      : zhCN.errors.COST_CENTER_VERSION_CONFLICT

    const openManager = async () => {
      await node
        .getByTestId(
          isDepartment ? "department-actions" : "cost-center-actions",
        )
        .click()
      await page.getByTestId(`assign-${testPrefix}-manager`).click()
      await expect(
        page.getByTestId(`${testPrefix}-manager-select`),
      ).toBeVisible()
    }

    await expect(managerSummary).toContainText(messages.unassigned)
    await openManager()
    await selectOption(
      page,
      `${testPrefix}-manager-select`,
      `${first.code} · Duplicate Manager (Probation)`,
    )
    await page.getByTestId(`cancel-${testPrefix}-manager`).click()
    await expect(page.getByRole("dialog")).toHaveCount(0)
    expect(await readOwner()).toEqual(owner)

    await openManager()
    await expect(
      page.getByTestId(`${testPrefix}-manager-select`),
    ).toContainText(messages.unassigned)
    await selectOption(
      page,
      `${testPrefix}-manager-select`,
      `${first.code} · Duplicate Manager (Probation)`,
    )
    await page.getByTestId(`confirm-${testPrefix}-manager`).click()
    await expect(
      page.getByTestId(`${testPrefix}-manager-updated-toast`),
    ).toBeVisible()
    await expect(managerSummary).toContainText(first.code)
    expect((await readOwner()).manager_id).toBe(first.id)
    expect((await readOwner()).version).toBe(2)
    const unchangedEmployee = (
      await EmployeesService.readEmployee({ path: { employee_id: first.id } })
    ).data
    expect(unchangedEmployee.department.id).toBe(otherDepartment.id)
    expect(unchangedEmployee.cost_center?.id).toBe(independentCost.id)

    await page.reload()
    await expect(node).toBeVisible()
    await expect(managerSummary).toContainText(first.code)
    await openManager()
    await expect(page.getByRole("dialog")).toContainText(messages.replaceTitle)
    await selectOption(
      page,
      `${testPrefix}-manager-select`,
      `${second.code} · Duplicate Manager (Active)`,
    )
    await page.getByTestId(`confirm-${testPrefix}-manager`).click()
    await expect(managerSummary).toContainText(second.code)
    expect((await readOwner()).manager_id).toBe(second.id)
    expect((await readOwner()).version).toBe(3)

    await openManager()
    await selectOption(
      page,
      `${testPrefix}-manager-select`,
      messages.unassigned,
    )
    await page.getByTestId(`confirm-${testPrefix}-manager`).click()
    await expect(managerSummary).toContainText(messages.unassigned)
    expect((await readOwner()).manager).toBeNull()
    expect((await readOwner()).version).toBe(4)
    await page.reload()
    await expect(node).toBeVisible()
    await expect(managerSummary).toContainText(messages.unassigned)

    await openManager()
    await setManager(first.id, 4)
    await selectOption(
      page,
      `${testPrefix}-manager-select`,
      `${second.code} · Duplicate Manager (Active)`,
    )
    await page.getByTestId(`confirm-${testPrefix}-manager`).click()
    await expect(
      page.getByTestId("error-toast").filter({ hasText: versionConflict }),
    ).toBeVisible()
    await expect(page.getByRole("dialog")).toBeVisible()
    await page.getByTestId(`cancel-${testPrefix}-manager`).click()

    await page.getByTestId("language-button").click()
    await page.getByTestId("language-zh").click()
    await expect(node).toBeVisible()
    await openManager()
    await expect(page.getByRole("dialog")).toContainText(
      chineseMessages.replaceTitle,
    )
    await setManager(second.id, 5)
    await selectOption(
      page,
      `${testPrefix}-manager-select`,
      `${first.code} · Duplicate Manager (试用期)`,
    )
    await page.getByTestId(`confirm-${testPrefix}-manager`).click()
    await expect(
      page
        .getByTestId("error-toast")
        .filter({ hasText: chineseVersionConflict }),
    ).toBeVisible()
    await page.getByTestId(`cancel-${testPrefix}-manager`).click()
    expect((await readOwner()).manager_id).toBe(second.id)
    expect((await readOwner()).version).toBe(6)

    await page.reload()
    await expect(node).toBeVisible()
    await expect(managerSummary).toContainText(second.code)
    await expect(managerSummary).toContainText("在职")
  })
}

test("an existing department manager can be cleared when employee options fail", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(
    `MGR-OPTIONS-${randomUserCode()}`,
    "Yuanchuan Technology",
  )
  const department = (
    await AdministrativeService.createDepartment({
      body: {
        company_id: company.id,
        code: `MGR-OPTIONS-D-${randomUserCode()}`,
        name: "People Operations",
        parent_id: null,
        sort_order: 0,
      },
    })
  ).data
  const position = (
    await PositionsService.createPosition({
      body: {
        company_id: company.id,
        code: `MGR-OPTIONS-P-${randomUserCode()}`,
        name: "HR Specialist",
      },
    })
  ).data
  const employee = await onboardEmployee({
    code: `MGR-OPTIONS-E-${randomUserCode()}`,
    name: "Current Manager",
    gender: null,
    status: "active",
    hire_date: "2026-01-01",
    company_id: company.id,
    department_id: department.id,
    position_id: position.id,
    supervisor_id: null,
    cost_center_id: null,
  })
  await AdministrativeService.setDepartmentManager({
    path: { department_id: department.id },
    body: { manager_id: employee.id, version: department.version },
  })

  await page.goto(`/administrative?company=${company.id}`)
  await expect(page.getByTestId("departments-ready")).toBeVisible()
  const node = page.locator(
    `[data-testid="department-item"][data-department-code="${department.code}"]`,
  )
  await page.route("**/api/v1/employees/", async (route) => {
    if (route.request().method() !== "GET") {
      await route.continue()
      return
    }
    await route.fulfill({
      status: 500,
      contentType: "application/json",
      body: JSON.stringify({
        detail: {
          code: "TEST_OPTIONS_UNAVAILABLE",
          message: "Employee options are unavailable",
        },
      }),
    })
  })
  await node.getByTestId("department-actions").click()
  await page.getByTestId("assign-department-manager").click()
  await expect(
    page.getByText(en.administrative.departments.manager.optionsError),
  ).toBeVisible({ timeout: 15_000 })
  await selectOption(
    page,
    "department-manager-select",
    en.administrative.departments.manager.unassigned,
  )
  const confirm = page.getByTestId("confirm-department-manager")
  await expect(confirm).toBeEnabled()
  await confirm.click()

  await expect(
    page.getByTestId("department-manager-updated-toast"),
  ).toBeVisible({ timeout: 15_000 })
  await expect(node.getByTestId("department-manager")).toContainText(
    en.administrative.departments.manager.unassigned,
  )
  const current = (
    await AdministrativeService.readDepartment({
      path: { department_id: department.id },
    })
  ).data
  expect(current.manager_id).toBeNull()
  expect(current.version).toBe(3)
})
