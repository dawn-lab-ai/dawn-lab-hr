import { expect, type Page, test } from "@playwright/test"
import {
  AdministrativeService,
  type CompanyPublic,
  CostCentersService,
  EmployeesService,
  PositionsService,
} from "../src/client"
import { client } from "../src/client/client.gen"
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

async function createCompany(code: string, name = "Yuanchuan Technology") {
  return (await AdministrativeService.createCompany({ body: { code, name } }))
    .data
}

async function createAdministrativeAssignment(company: CompanyPublic) {
  const department = (
    await AdministrativeService.createDepartment({
      body: {
        company_id: company.id,
        code: `D-${randomUserCode()}`,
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
        code: `P-${randomUserCode()}`,
        name: "HR Specialist",
      },
    })
  ).data
  return { department, position }
}

async function selectOption(page: Page, triggerTestId: string, name: string) {
  await page.getByTestId(triggerTestId).click()
  await page.getByRole("option", { name, exact: true }).click()
}

function employeeRow(page: Page, code: string) {
  return page.locator(
    `[data-testid="employee-row"][data-employee-code="${code}"]`,
  )
}

async function showEmployees(page: Page) {
  await expect(page.getByTestId("employees-ready")).toBeVisible()
  const pagination = page.getByTestId("table-pagination")
  if (await pagination.isVisible()) {
    await pagination.getByRole("combobox").click()
    await page.getByRole("option", { name: "50", exact: true }).click()
  }
}

test("onboards an active employee with unassigned cost and shows the current list and detail", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`EMP-A-${randomUserCode()}`)
  const { department, position } = await createAdministrativeAssignment(company)

  await page.goto("/employees")
  await expect(
    page.getByRole("heading", { name: "Employees", exact: true }),
  ).toBeVisible()
  for (const name of [
    "Administrative Organization",
    "Positions",
    "Employees",
    "Cost Centers",
  ]) {
    await expect(page.getByRole("link", { name, exact: true })).toBeVisible()
  }
  await expect(page.getByTestId("business-breadcrumb")).toContainText(
    "Employees",
  )
  await showEmployees(page)

  const cancelledCode = `EMP-CANCEL-${randomUserCode()}`
  await page.getByTestId("add-employee").click()
  await page.getByTestId("employee-code-input").fill(cancelledCode)
  await page.getByTestId("cancel-create-employee").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await expect(employeeRow(page, cancelledCode)).toHaveCount(0)

  const code = `EMP-ACTIVE-${randomUserCode()}`
  await page.getByTestId("add-employee").click()
  await page.getByTestId("employee-code-input").fill(code)
  await page.getByTestId("employee-name-input").fill("Lin Lan")
  await page.getByTestId("employee-hire-date-input").fill("2026-01-15")
  await selectOption(page, "employee-status", "Active")
  await selectOption(
    page,
    "employee-company",
    `${company.code} · ${company.name}`,
  )
  await selectOption(
    page,
    "employee-department",
    `${department.code} · ${department.name}`,
  )
  await selectOption(
    page,
    "employee-position",
    `${position.code} · ${position.name}`,
  )
  await expect(page.getByTestId("employee-cost-center")).toContainText(
    "Unassigned",
  )
  await page.getByTestId("save-employee").click()

  await expect(page.getByTestId("employee-created-toast")).toBeVisible()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  const row = employeeRow(page, code)
  await expect(row).toBeVisible()
  await expect(row).toContainText("Lin Lan")
  await expect(row).toContainText(department.name)
  await expect(row).toContainText(position.name)
  await expect(row).toContainText("Unassigned")
  await expect(row).toContainText("Active")
  await expect(row).toContainText("2026-01-15")

  await row.getByTestId("view-employee").click()
  await expect(page.getByTestId("employee-detail")).toBeVisible()
  await expect(page.getByTestId("employee-detail-code")).toHaveText(code)
  await expect(page.getByTestId("employee-detail-company")).toContainText(
    `${company.code} · ${company.name}`,
  )
  await expect(page.getByTestId("employee-detail-department")).toContainText(
    `${department.code} · ${department.name}`,
  )
  await expect(page.getByTestId("employee-detail-position")).toContainText(
    `${position.code} · ${position.name}`,
  )
  await expect(page.getByTestId("employee-detail-cost-center")).toHaveText(
    "Unassigned",
  )
  await page.getByTestId("close-employee-detail").click()

  await page.reload()
  await showEmployees(page)
  await expect(employeeRow(page, code)).toBeVisible()
})

test("probation, supervisor, independent cross-company cost, conflict, and bilingual behavior persist", async ({
  page,
}) => {
  test.setTimeout(60_000)
  await bootstrap(page)
  const administrativeCompany = await createCompany(`EMP-P-${randomUserCode()}`)
  const otherAdministrativeCompany = await createCompany(
    `EMP-O-${randomUserCode()}`,
    "Xinglan Manufacturing",
  )
  const assignment = await createAdministrativeAssignment(administrativeCompany)
  const otherAssignment = await createAdministrativeAssignment(
    otherAdministrativeCompany,
  )
  const supervisorCode = `EMP-SUP-${randomUserCode()}`
  const supervisor = (
    await EmployeesService.onboardEmployee({
      body: {
        code: supervisorCode,
        name: "Lin Lan",
        gender: null,
        status: "active",
        hire_date: "2026-01-01",
        company_id: administrativeCompany.id,
        department_id: assignment.department.id,
        position_id: assignment.position.id,
        supervisor_id: null,
        cost_center_id: null,
      },
    })
  ).data
  const costCompany = await createCompany(
    `EMP-C-${randomUserCode()}`,
    "Xinglan Cost Company",
  )
  const root = (
    await CostCentersService.createCostCenter({
      body: {
        company_id: costCompany.id,
        code: `COST-ROOT-${randomUserCode()}`,
        name: "Manufacturing Cost",
        parent_id: null,
        sort_order: 0,
      },
    })
  ).data
  const child = (
    await CostCentersService.createCostCenter({
      body: {
        company_id: costCompany.id,
        code: `COST-CHILD-${randomUserCode()}`,
        name: "Assembly Line",
        parent_id: root.id,
        sort_order: 0,
      },
    })
  ).data
  const costPath = `${root.code} · ${root.name} / ${child.code} · ${child.name}`

  await page.goto("/employees")
  await showEmployees(page)
  const code = `EMP-PROB-${randomUserCode()}`
  await page.getByTestId("add-employee").click()
  await page.getByTestId("employee-code-input").fill(code)
  await page.getByTestId("employee-name-input").fill("Lin Lan")
  await page.getByTestId("employee-hire-date-input").fill("2026-02-01")
  await selectOption(page, "employee-status", "Probation")
  await selectOption(page, "employee-gender", "Female")
  await selectOption(
    page,
    "employee-company",
    `${administrativeCompany.code} · ${administrativeCompany.name}`,
  )
  await selectOption(
    page,
    "employee-department",
    `${assignment.department.code} · ${assignment.department.name}`,
  )
  await selectOption(
    page,
    "employee-position",
    `${assignment.position.code} · ${assignment.position.name}`,
  )
  await selectOption(
    page,
    "employee-cost-company",
    `${costCompany.code} · ${costCompany.name}`,
  )
  await selectOption(page, "employee-cost-center", `${costPath} (Active)`)

  await selectOption(
    page,
    "employee-company",
    `${otherAdministrativeCompany.code} · ${otherAdministrativeCompany.name}`,
  )
  await expect(page.getByTestId("employee-cost-center")).toContainText(costPath)
  await selectOption(
    page,
    "employee-department",
    `${otherAssignment.department.code} · ${otherAssignment.department.name}`,
  )
  await selectOption(
    page,
    "employee-position",
    `${otherAssignment.position.code} · ${otherAssignment.position.name}`,
  )
  await selectOption(
    page,
    "employee-company",
    `${administrativeCompany.code} · ${administrativeCompany.name}`,
  )
  await expect(page.getByTestId("employee-cost-center")).toContainText(costPath)
  await selectOption(
    page,
    "employee-department",
    `${assignment.department.code} · ${assignment.department.name}`,
  )
  await selectOption(
    page,
    "employee-position",
    `${assignment.position.code} · ${assignment.position.name}`,
  )
  await selectOption(
    page,
    "employee-supervisor",
    `${supervisor.code} · Lin Lan`,
  )
  await page.getByTestId("save-employee").click()

  await expect(page.getByTestId("employee-created-toast")).toBeVisible()
  const row = employeeRow(page, code)
  await expect(row).toContainText("Probation")
  await expect(row).toContainText(supervisorCode)
  await expect(row).toContainText(costPath)
  await row.getByTestId("view-employee").click()
  await expect(page.getByTestId("employee-detail-supervisor")).toHaveText(
    `${supervisor.code} · Lin Lan`,
  )
  await expect(page.getByTestId("employee-detail-cost-company")).toHaveText(
    `${costCompany.code} · ${costCompany.name}`,
  )
  await expect(page.getByTestId("employee-detail-cost-center")).toContainText(
    costPath,
  )
  await page.getByTestId("close-employee-detail").click()

  await page.getByTestId("language-button").click()
  await expect(page.getByTestId("language-zh")).toBeVisible()
  await page.getByTestId("language-zh").click()
  await expect(
    page.getByRole("heading", { name: "员工", exact: true }),
  ).toBeVisible()
  await expect(
    page.getByRole("link", { name: "员工", exact: true }),
  ).toBeVisible()

  const duplicateCode = code.toLowerCase()
  await page.getByTestId("add-employee").click()
  await page.getByTestId("employee-code-input").fill(duplicateCode)
  await page.getByTestId("employee-name-input").fill("林岚")
  await page.getByTestId("employee-hire-date-input").fill("2026-02-01")
  await selectOption(page, "employee-status", "在职")
  await selectOption(
    page,
    "employee-company",
    `${administrativeCompany.code} · ${administrativeCompany.name}`,
  )
  await selectOption(
    page,
    "employee-department",
    `${assignment.department.code} · ${assignment.department.name}`,
  )
  await selectOption(
    page,
    "employee-position",
    `${assignment.position.code} · ${assignment.position.name}`,
  )
  await page.getByTestId("save-employee").click()
  await expect(
    page.getByTestId("error-toast").filter({ hasText: "此工号已占用。" }),
  ).toBeVisible()
  await expect(page.getByRole("dialog")).toBeVisible()
  await expect(page.getByTestId("employee-code-input")).toHaveValue(
    duplicateCode,
  )
  await page.getByTestId("cancel-create-employee").click()
  await expect(employeeRow(page, duplicateCode)).toHaveCount(0)

  const supervisorDetail = await EmployeesService.readEmployee({
    path: { employee_id: supervisor.id },
  })
  expect(supervisorDetail.data.id).toBe(supervisor.id)
})

test("employee navigation preserves independent administrative, position, and cost-center URLs", async ({
  page,
}) => {
  await bootstrap(page)
  const costCompany = await createCompany(`NAV-COST-${randomUserCode()}`)
  const administrativeCompany = await createCompany(
    `NAV-ADMIN-${randomUserCode()}`,
  )
  const positionCompany = await createCompany(`NAV-POS-${randomUserCode()}`)

  await page.goto(`/cost-centers?company=${costCompany.id}`)
  await expect(page.getByTestId("cost-centers-ready")).toBeVisible()
  await page.getByRole("link", { name: "Employees", exact: true }).click()
  await expect(page).toHaveURL("/employees")
  await expect(page.getByTestId("company-selector")).toHaveCount(0)
  await expect(page.getByTestId("business-breadcrumb")).toContainText(
    "Foundation",
  )

  await page
    .getByRole("link", { name: "Administrative Organization", exact: true })
    .click()
  await expect(page).toHaveURL("/administrative")
  await selectOption(
    page,
    "company-selector",
    `${administrativeCompany.code} · ${administrativeCompany.name}`,
  )
  await expect(page).toHaveURL(
    `/administrative?company=${administrativeCompany.id}`,
  )
  await page.getByRole("link", { name: "Positions", exact: true }).click()
  await expect(page).toHaveURL("/positions")
  await selectOption(
    page,
    "company-selector",
    `${positionCompany.code} · ${positionCompany.name}`,
  )
  await expect(page).toHaveURL(`/positions?company=${positionCompany.id}`)

  await page.getByRole("link", { name: "Employees", exact: true }).click()
  await expect(page).toHaveURL("/employees")
  await page.getByRole("link", { name: "Cost Centers", exact: true }).click()
  await expect(page).toHaveURL(`/cost-centers?company=${costCompany.id}`)
  await page.getByTestId("reset-company-filter").click()
  await expect(page).toHaveURL("/cost-centers")

  await page.getByRole("link", { name: "Employees", exact: true }).click()
  await page
    .getByRole("link", { name: "Administrative Organization", exact: true })
    .click()
  await expect(page).toHaveURL(
    `/administrative?company=${administrativeCompany.id}`,
  )
  await page.getByRole("link", { name: "Positions", exact: true }).click()
  await expect(page).toHaveURL(`/positions?company=${positionCompany.id}`)
})
