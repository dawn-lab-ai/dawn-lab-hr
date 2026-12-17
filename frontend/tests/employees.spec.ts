import { expect, type Page, test } from "@playwright/test"
import {
  AdministrativeService,
  type CompanyPublic,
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

async function onboardEmployee(body: EmployeeCreate) {
  return (await EmployeesService.onboardEmployee({ body })).data
}

async function createCostCenter(
  company: CompanyPublic,
  code: string,
  name: string,
) {
  return (
    await CostCentersService.createCostCenter({
      body: {
        company_id: company.id,
        code,
        name,
        parent_id: null,
        sort_order: 0,
      },
    })
  ).data
}

async function openEmployeeEdit(page: Page, code: string) {
  await employeeRow(page, code).getByTestId("employee-actions-menu").click()
  await page.getByTestId("edit-employee").click()
  await expect(page.getByTestId("edit-employee-name-input")).toBeVisible()
}

async function openEmployeeConfirmation(page: Page, code: string) {
  await employeeRow(page, code).getByTestId("employee-actions-menu").click()
  await page.getByTestId("confirm-employee").click()
  await expect(page.getByTestId("confirm-employee-submit")).toBeVisible()
}

async function readEmployee(employeeId: string) {
  return (
    await EmployeesService.readEmployee({ path: { employee_id: employeeId } })
  ).data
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

async function showEmployees(page: Page, companyId: string) {
  const url = new URL(page.url())
  if (url.searchParams.get("company") !== companyId) {
    url.searchParams.set("company", companyId)
    url.searchParams.delete("page")
    await page.goto(`${url.pathname}${url.search}`)
  }
  await expect(page.getByTestId("employees-ready")).toBeVisible()
  const pagination = page.getByTestId("table-pagination")
  if (await pagination.isVisible()) {
    await pagination.getByRole("combobox").click()
    await page.getByRole("option", { name: "50", exact: true }).click()
  }
}

async function captureEmployeeQuery(page: Page, action: () => Promise<void>) {
  const responsePromise = page.waitForResponse(
    (response) =>
      response.request().method() === "GET" &&
      new URL(response.url()).pathname.endsWith("/api/v1/employees/"),
  )
  await action()
  const response = await responsePromise
  expect(response.ok()).toBe(true)
  return new URL(response.url()).searchParams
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
  await showEmployees(page, company.id)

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
  await showEmployees(page, company.id)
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
  await showEmployees(page, administrativeCompany.id)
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

test("ordinary edit is cancellable, keeps relations independent, and persists without illegal shortcuts", async ({
  page,
}) => {
  test.setTimeout(120_000)
  await bootstrap(page)
  const company = await createCompany(`EMP-EDIT-A-${randomUserCode()}`)
  const original = await createAdministrativeAssignment(company)
  const newDepartment = (
    await AdministrativeService.createDepartment({
      body: {
        company_id: company.id,
        code: `EMP-EDIT-D2-${randomUserCode()}`,
        name: "Engineering",
        parent_id: null,
        sort_order: 0,
      },
    })
  ).data
  const newPosition = (
    await PositionsService.createPosition({
      body: {
        company_id: company.id,
        code: `EMP-EDIT-P2-${randomUserCode()}`,
        name: "Engineering Manager",
      },
    })
  ).data
  const originalSupervisor = await onboardEmployee({
    code: `EMP-EDIT-S1-${randomUserCode()}`,
    name: "Original Supervisor",
    gender: null,
    status: "active",
    hire_date: "2026-01-01",
    company_id: company.id,
    department_id: original.department.id,
    position_id: original.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })
  const newSupervisor = await onboardEmployee({
    code: `EMP-EDIT-S2-${randomUserCode()}`,
    name: "New Supervisor",
    gender: null,
    status: "active",
    hire_date: "2026-01-02",
    company_id: company.id,
    department_id: original.department.id,
    position_id: original.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })
  const originalCostCompany = await createCompany(
    `EMP-EDIT-C1-${randomUserCode()}`,
    "Original Cost Company",
  )
  const originalCostCenter = await createCostCenter(
    originalCostCompany,
    `EMP-EDIT-CC1-${randomUserCode()}`,
    "Original Cost",
  )
  const newCostCompany = await createCompany(
    `EMP-EDIT-C2-${randomUserCode()}`,
    "Independent Cost Company",
  )
  const newCostCenter = await createCostCenter(
    newCostCompany,
    `EMP-EDIT-CC2-${randomUserCode()}`,
    "Independent Cost",
  )
  const originalPositionLabel = `${original.position.code} · ${original.position.name}`
  const newDepartmentLabel = `${newDepartment.code} · ${newDepartment.name}`
  const newPositionLabel = `${newPosition.code} · ${newPosition.name}`
  const originalSupervisorLabel = `${originalSupervisor.code} · ${originalSupervisor.name}`
  const newSupervisorLabel = `${newSupervisor.code} · ${newSupervisor.name}`
  const originalCostPath = `${originalCostCenter.code} · ${originalCostCenter.name}`
  const newCostPath = `${newCostCenter.code} · ${newCostCenter.name}`
  const employee = await onboardEmployee({
    code: `EMP-EDIT-${randomUserCode()}`,
    name: "Before Edit",
    gender: "male",
    status: "active",
    hire_date: "2026-03-01",
    company_id: company.id,
    department_id: original.department.id,
    position_id: original.position.id,
    supervisor_id: originalSupervisor.id,
    cost_center_id: originalCostCenter.id,
  })

  await page.goto("/employees")
  await showEmployees(page, company.id)
  const row = employeeRow(page, employee.code)
  await expect(row).toBeVisible()

  await openEmployeeEdit(page, employee.code)
  await page.getByTestId("edit-employee-name-input").fill("Cancelled Edit")
  await selectOption(page, "edit-employee-department", newDepartmentLabel)
  await expect(page.getByTestId("edit-employee-position")).toContainText(
    originalPositionLabel,
  )
  await expect(page.getByTestId("edit-employee-supervisor")).toContainText(
    originalSupervisorLabel,
  )
  await expect(page.getByTestId("edit-employee-cost-center")).toContainText(
    originalCostPath,
  )
  await page.getByTestId("cancel-edit-employee").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  expect(await readEmployee(employee.id)).toEqual(employee)

  await openEmployeeEdit(page, employee.code)
  const dialog = page.getByRole("dialog")
  await expect(page.getByTestId("edit-employee-code")).toHaveText(employee.code)
  await expect(page.getByTestId("edit-employee-company")).toContainText(
    `${company.code} · ${company.name}`,
  )
  await expect(page.getByTestId("edit-employee-hire-date")).toHaveText(
    employee.hire_date,
  )
  await expect(page.getByTestId("edit-employee-status")).toContainText(
    en.employees.status.active,
  )
  await expect(
    dialog.getByRole("combobox", {
      name: en.employees.form.companyLabel,
      exact: true,
    }),
  ).toHaveCount(0)
  await expect(
    dialog.getByRole("combobox", {
      name: en.employees.form.statusLabel,
      exact: true,
    }),
  ).toHaveCount(0)
  await expect(dialog.getByTestId("employee-company")).toHaveCount(0)
  await expect(dialog.getByTestId("employee-status")).toHaveCount(0)

  await page.getByTestId("edit-employee-name-input").fill("After Edit")
  await selectOption(page, "edit-employee-gender", en.employees.gender.female)
  await selectOption(page, "edit-employee-department", newDepartmentLabel)
  await expect(page.getByTestId("edit-employee-position")).toContainText(
    originalPositionLabel,
  )
  await expect(page.getByTestId("edit-employee-supervisor")).toContainText(
    originalSupervisorLabel,
  )
  await expect(page.getByTestId("edit-employee-cost-center")).toContainText(
    originalCostPath,
  )
  await selectOption(page, "edit-employee-position", newPositionLabel)
  await expect(page.getByTestId("edit-employee-department")).toContainText(
    newDepartmentLabel,
  )
  await expect(page.getByTestId("edit-employee-supervisor")).toContainText(
    originalSupervisorLabel,
  )
  await expect(page.getByTestId("edit-employee-cost-center")).toContainText(
    originalCostPath,
  )
  await selectOption(page, "edit-employee-supervisor", newSupervisorLabel)
  await expect(page.getByTestId("edit-employee-department")).toContainText(
    newDepartmentLabel,
  )
  await expect(page.getByTestId("edit-employee-position")).toContainText(
    newPositionLabel,
  )
  await expect(page.getByTestId("edit-employee-cost-center")).toContainText(
    originalCostPath,
  )
  await selectOption(
    page,
    "edit-employee-cost-company",
    `${newCostCompany.code} · ${newCostCompany.name}`,
  )
  await selectOption(
    page,
    "edit-employee-cost-center",
    `${newCostPath} (${en.administrative.active})`,
  )
  await expect(page.getByTestId("edit-employee-department")).toContainText(
    newDepartmentLabel,
  )
  await expect(page.getByTestId("edit-employee-position")).toContainText(
    newPositionLabel,
  )
  await expect(page.getByTestId("edit-employee-supervisor")).toContainText(
    newSupervisorLabel,
  )
  await page.getByTestId("save-edit-employee").click()

  await expect(page.getByTestId("employee-updated-toast")).toBeVisible()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await expect(row).toContainText("After Edit")
  await expect(row).toContainText(newDepartment.name)
  await expect(row).toContainText(newPosition.name)
  await expect(row).toContainText(newSupervisor.code)
  await expect(row).toContainText(newCostPath)
  await expect(row).toContainText(company.name)
  await expect(row).toContainText(employee.hire_date)
  await expect(row).toContainText(en.employees.status.active)
  const updated = await readEmployee(employee.id)
  expect(updated.name).toBe("After Edit")
  expect(updated.gender).toBe("female")
  expect(updated.status).toBe("active")
  expect(updated.hire_date).toBe(employee.hire_date)
  expect(updated.company.id).toBe(company.id)
  expect(updated.department.id).toBe(newDepartment.id)
  expect(updated.position.id).toBe(newPosition.id)
  expect(updated.supervisor?.id).toBe(newSupervisor.id)
  expect(updated.cost_center?.id).toBe(newCostCenter.id)
  expect(updated.version).toBe(employee.version + 1)

  await page.reload()
  await showEmployees(page, company.id)
  await expect(row).toContainText("After Edit")
  await expect(row).toContainText(newDepartment.name)
  await expect(row).toContainText(newPosition.name)
  await expect(row).toContainText(newSupervisor.code)
  await expect(row).toContainText(newCostPath)

  await openEmployeeEdit(page, employee.code)
  await selectOption(
    page,
    "edit-employee-gender",
    en.employees.gender.unspecified,
  )
  await selectOption(
    page,
    "edit-employee-supervisor",
    en.employees.form.noSupervisor,
  )
  await selectOption(page, "edit-employee-cost-center", en.employees.unassigned)
  await expect(page.getByTestId("edit-employee-department")).toContainText(
    newDepartmentLabel,
  )
  await expect(page.getByTestId("edit-employee-position")).toContainText(
    newPositionLabel,
  )
  await page.getByTestId("save-edit-employee").click()
  await expect(page.getByTestId("employee-updated-toast").last()).toBeVisible()
  const cleared = await readEmployee(employee.id)
  expect(cleared.gender).toBeNull()
  expect(cleared.supervisor).toBeNull()
  expect(cleared.cost_center).toBeNull()
  expect(cleared.department.id).toBe(newDepartment.id)
  expect(cleared.position.id).toBe(newPosition.id)

  await page.reload()
  await showEmployees(page, company.id)
  await expect(row).toContainText(newDepartment.name)
  await expect(row).toContainText(newPosition.name)
  await expect(row).toContainText(en.employees.unassigned)
})

test("independent confirmation is cancellable, conflict-safe, and preserves every assignment after refresh", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`EMP-CONFIRM-A-${randomUserCode()}`)
  const { department, position } = await createAdministrativeAssignment(company)
  const supervisor = await onboardEmployee({
    code: `EMP-CONFIRM-S-${randomUserCode()}`,
    name: "Confirmation Supervisor",
    gender: null,
    status: "active",
    hire_date: "2026-01-01",
    company_id: company.id,
    department_id: department.id,
    position_id: position.id,
    supervisor_id: null,
    cost_center_id: null,
  })
  const costCompany = await createCompany(
    `EMP-CONFIRM-C-${randomUserCode()}`,
    "Confirmation Cost Company",
  )
  const costCenter = await createCostCenter(
    costCompany,
    `EMP-CONFIRM-CC-${randomUserCode()}`,
    "Confirmation Cost",
  )
  const costPath = `${costCenter.code} · ${costCenter.name}`
  const employee = await onboardEmployee({
    code: `EMP-CONFIRM-${randomUserCode()}`,
    name: "Probation Employee",
    gender: "female",
    status: "probation",
    hire_date: "2026-04-01",
    company_id: company.id,
    department_id: department.id,
    position_id: position.id,
    supervisor_id: supervisor.id,
    cost_center_id: costCenter.id,
  })

  await page.goto("/employees")
  await showEmployees(page, company.id)
  const row = employeeRow(page, employee.code)
  await expect(row).toContainText(en.employees.status.probation)

  await openEmployeeConfirmation(page, employee.code)
  await expect(page.getByTestId("cancel-confirm-employee")).toHaveText(
    en.employees.form.cancel,
  )
  await page.getByTestId("cancel-confirm-employee").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  expect(await readEmployee(employee.id)).toEqual(employee)
  await expect(row).toContainText(en.employees.status.probation)

  await openEmployeeConfirmation(page, employee.code)
  await EmployeesService.updateEmployee({
    path: { employee_id: employee.id },
    body: { name: "Concurrent Before Confirmation", version: employee.version },
  })
  await page.getByTestId("confirm-employee-submit").click()
  await expect(
    page
      .getByTestId("error-toast")
      .filter({ hasText: en.errors.EMPLOYEE_VERSION_CONFLICT }),
  ).toBeVisible()
  await expect(page.getByRole("dialog")).toBeVisible()
  await page.getByTestId("cancel-confirm-employee").click()
  const concurrent = await readEmployee(employee.id)
  expect(concurrent.status).toBe("probation")
  expect(concurrent.version).toBe(employee.version + 1)

  await page.getByTestId("language-button").click()
  await page.getByTestId("language-zh").click()
  await openEmployeeConfirmation(page, employee.code)
  await expect(page.getByTestId("cancel-confirm-employee")).toHaveText(
    zhCN.employees.form.cancel,
  )
  await page.getByTestId("confirm-employee-submit").click()
  await expect(page.getByTestId("employee-confirmed-toast")).toBeVisible()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await expect(row).toContainText(zhCN.employees.status.active)
  await expect(row).toContainText(employee.hire_date)
  await expect(row).toContainText(department.name)
  await expect(row).toContainText(position.name)
  await expect(row).toContainText(supervisor.code)
  await expect(row).toContainText(costPath)

  const confirmed = await readEmployee(employee.id)
  expect(confirmed.status).toBe("active")
  expect(confirmed.name).toBe(concurrent.name)
  expect(confirmed.gender).toBe(employee.gender)
  expect(confirmed.hire_date).toBe(employee.hire_date)
  expect(confirmed.company.id).toBe(company.id)
  expect(confirmed.department.id).toBe(department.id)
  expect(confirmed.position.id).toBe(position.id)
  expect(confirmed.supervisor?.id).toBe(supervisor.id)
  expect(confirmed.cost_center?.id).toBe(costCenter.id)
  expect(confirmed.version).toBe(concurrent.version + 1)

  await page.reload()
  await showEmployees(page, company.id)
  await expect(row).toContainText(zhCN.employees.status.active)
  await expect(row).toContainText(employee.hire_date)
  await expect(row).toContainText(department.name)
  await expect(row).toContainText(position.name)
  await expect(row).toContainText(supervisor.code)
  await expect(row).toContainText(costPath)
})

test("stale ordinary edits show Chinese and English version conflicts and retain each draft", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`EMP-STALE-A-${randomUserCode()}`)
  const original = await createAdministrativeAssignment(company)
  const newDepartment = (
    await AdministrativeService.createDepartment({
      body: {
        company_id: company.id,
        code: `EMP-STALE-D2-${randomUserCode()}`,
        name: "Stale Draft Department",
        parent_id: null,
        sort_order: 0,
      },
    })
  ).data
  const originalDepartmentLabel = `${original.department.code} · ${original.department.name}`
  const newDepartmentLabel = `${newDepartment.code} · ${newDepartment.name}`
  const employee = await onboardEmployee({
    code: `EMP-STALE-${randomUserCode()}`,
    name: "Stale Original",
    gender: null,
    status: "active",
    hire_date: "2026-05-01",
    company_id: company.id,
    department_id: original.department.id,
    position_id: original.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })

  await page.goto("/employees")
  await showEmployees(page, company.id)
  const row = employeeRow(page, employee.code)
  await openEmployeeEdit(page, employee.code)
  const dialog = page.getByRole("dialog")
  await expect(dialog).toContainText(en.employees.form.nameLabel)
  await expect(dialog).toContainText(en.employees.form.departmentLabel)
  await expect(page.getByTestId("cancel-edit-employee")).toHaveText(
    en.employees.form.cancel,
  )
  await page.getByTestId("edit-employee-name-input").fill("English Draft")
  await selectOption(page, "edit-employee-department", newDepartmentLabel)
  await EmployeesService.updateEmployee({
    path: { employee_id: employee.id },
    body: { name: "Concurrent English", version: employee.version },
  })
  await page.getByTestId("save-edit-employee").click()
  await expect(
    page
      .getByTestId("error-toast")
      .filter({ hasText: en.errors.EMPLOYEE_VERSION_CONFLICT }),
  ).toBeVisible()
  await expect(dialog).toBeVisible()
  await expect(page.getByTestId("edit-employee-name-input")).toHaveValue(
    "English Draft",
  )
  await expect(page.getByTestId("edit-employee-department")).toContainText(
    newDepartmentLabel,
  )
  await page.getByTestId("cancel-edit-employee").click()
  await expect(row).toContainText("Concurrent English")
  expect((await readEmployee(employee.id)).name).toBe("Concurrent English")

  await page.getByTestId("language-button").click()
  await page.getByTestId("language-zh").click()
  const beforeChineseConflict = await readEmployee(employee.id)
  await openEmployeeEdit(page, employee.code)
  await expect(dialog).toContainText(zhCN.employees.form.nameLabel)
  await expect(dialog).toContainText(zhCN.employees.form.departmentLabel)
  await expect(page.getByTestId("cancel-edit-employee")).toHaveText(
    zhCN.employees.form.cancel,
  )
  await page.getByTestId("edit-employee-name-input").fill("中文草稿")
  await selectOption(page, "edit-employee-department", originalDepartmentLabel)
  await EmployeesService.updateEmployee({
    path: { employee_id: employee.id },
    body: { name: "第二次并发修改", version: beforeChineseConflict.version },
  })
  await page.getByTestId("save-edit-employee").click()
  await expect(
    page
      .getByTestId("error-toast")
      .filter({ hasText: zhCN.errors.EMPLOYEE_VERSION_CONFLICT }),
  ).toBeVisible()
  await expect(dialog).toBeVisible()
  await expect(page.getByTestId("edit-employee-name-input")).toHaveValue(
    "中文草稿",
  )
  await expect(page.getByTestId("edit-employee-department")).toContainText(
    originalDepartmentLabel,
  )
  await page.getByTestId("cancel-edit-employee").click()
  await expect(row).toContainText("第二次并发修改")
  expect((await readEmployee(employee.id)).name).toBe("第二次并发修改")

  await page.reload()
  await showEmployees(page, company.id)
  await expect(row).toContainText("第二次并发修改")
  await expect(row).not.toContainText("中文草稿")
})

test("combined filters own server requests, URL history, deep links, and reset", async ({
  page,
}) => {
  test.setTimeout(120_000)
  await bootstrap(page)
  const administrativeCompany = await createCompany(
    `FILTER-ADMIN-${randomUserCode()}`,
    "Yuanchuan Filter Admin",
  )
  const otherAdministrativeCompany = await createCompany(
    `FILTER-OTHER-${randomUserCode()}`,
    "Xinglan Filter Admin",
  )
  const costCompany = await createCompany(
    `FILTER-COST-${randomUserCode()}`,
    "Xinglan Filter Cost",
  )
  const otherCostCompany = await createCompany(
    `FILTER-COST-OTHER-${randomUserCode()}`,
    "Independent Filter Cost",
  )
  const administrative = await createAdministrativeAssignment(
    administrativeCompany,
  )
  const otherAdministrative = await createAdministrativeAssignment(
    otherAdministrativeCompany,
  )
  const childDepartment = (
    await AdministrativeService.createDepartment({
      body: {
        company_id: administrativeCompany.id,
        code: `FILTER-DEPT-CHILD-${randomUserCode()}`,
        name: "Filter Child Department",
        parent_id: administrative.department.id,
        sort_order: 0,
      },
    })
  ).data
  const rootCostCenter = await createCostCenter(
    costCompany,
    `FILTER-COST-ROOT-${randomUserCode()}`,
    "Filter Root Cost",
  )
  const childCostCenter = (
    await CostCentersService.createCostCenter({
      body: {
        company_id: costCompany.id,
        code: `FILTER-COST-CHILD-${randomUserCode()}`,
        name: "Filter Child Cost",
        parent_id: rootCostCenter.id,
        sort_order: 0,
      },
    })
  ).data
  const otherCostCenter = await createCostCenter(
    otherCostCompany,
    `FILTER-OTHER-COST-${randomUserCode()}`,
    "Other Company Cost",
  )
  const prefix = `FILTER-EMP-${randomUserCode()}`
  for (let index = 1; index <= 6; index++) {
    await onboardEmployee({
      code: `${prefix}-${index}`,
      name: `Filter Employee ${index}`,
      gender: null,
      status: "active",
      hire_date: "2026-01-01",
      company_id: administrativeCompany.id,
      department_id:
        index <= 3 ? childDepartment.id : administrative.department.id,
      position_id: administrative.position.id,
      supervisor_id: null,
      cost_center_id: index % 2 === 0 ? rootCostCenter.id : childCostCenter.id,
    })
  }
  const controls = [
    {
      code: `${prefix}-OTHER-ADMIN`,
      company: otherAdministrativeCompany,
      assignment: otherAdministrative,
      costCenterId: childCostCenter.id,
    },
    {
      code: `${prefix}-OTHER-COST`,
      company: administrativeCompany,
      assignment: administrative,
      costCenterId: otherCostCenter.id,
    },
    {
      code: `${prefix}-UNASSIGNED`,
      company: administrativeCompany,
      assignment: administrative,
      costCenterId: null,
    },
  ]
  for (const control of controls) {
    await onboardEmployee({
      code: control.code,
      name: "Filter Control",
      gender: null,
      status: "active",
      hire_date: "2026-01-01",
      company_id: control.company.id,
      department_id: control.assignment.department.id,
      position_id: control.assignment.position.id,
      supervisor_id: null,
      cost_center_id: control.costCenterId,
    })
  }

  await page.goto("/employees")
  await expect(page.getByTestId("employees-ready")).toBeVisible()
  let query = await captureEmployeeQuery(page, () =>
    selectOption(
      page,
      "employee-company-filter",
      `${administrativeCompany.code} · ${administrativeCompany.name}`,
    ),
  )
  query = await captureEmployeeQuery(page, () =>
    selectOption(
      page,
      "employee-cost-company-filter",
      `${costCompany.code} · ${costCompany.name}`,
    ),
  )
  expect(query.get("company_id")).toBe(administrativeCompany.id)
  expect(query.get("cost_company_id")).toBe(costCompany.id)
  await expect(page.getByTestId("employee-filtered-count")).toHaveText(
    "6 matching",
  )
  await expect(page.getByTestId("header-administrative-filter")).toContainText(
    administrativeCompany.code,
  )
  await expect(page.getByTestId("header-cost-filter")).toContainText(
    costCompany.code,
  )
  await expect(
    page.getByTestId("header-administrative-filter-status"),
  ).toHaveText("Active")
  await expect(page.getByTestId("header-cost-filter-status")).toHaveText(
    "Active",
  )
  for (const control of controls) {
    await expect(employeeRow(page, control.code)).toHaveCount(0)
  }

  query = await captureEmployeeQuery(page, () =>
    selectOption(
      page,
      "employee-cost-center-filter",
      `${rootCostCenter.code} · ${rootCostCenter.name}`,
    ),
  )
  expect(query.get("cost_center_id")).toBe(rootCostCenter.id)
  expect(query.get("cost_center_scope")).toBe("subtree")
  await expect(page.getByTestId("employee-filtered-count")).toHaveText(
    "6 matching",
  )
  query = await captureEmployeeQuery(page, () =>
    selectOption(
      page,
      "employee-company-filter",
      `${otherAdministrativeCompany.code} · ${otherAdministrativeCompany.name}`,
    ),
  )
  expect(query.get("company_id")).toBe(otherAdministrativeCompany.id)
  expect(query.get("cost_company_id")).toBe(costCompany.id)
  expect(query.get("cost_center_id")).toBe(rootCostCenter.id)
  await expect(page.getByTestId("employee-cost-center-filter")).toContainText(
    rootCostCenter.code,
  )
  await expect(page.getByTestId("employee-filtered-count")).toHaveText(
    "1 matching",
  )
  await captureEmployeeQuery(page, () =>
    selectOption(
      page,
      "employee-company-filter",
      `${administrativeCompany.code} · ${administrativeCompany.name}`,
    ),
  )
  await expect(page.getByTestId("employee-filtered-count")).toHaveText(
    "6 matching",
  )
  await captureEmployeeQuery(page, () =>
    selectOption(page, "employee-cost-center-filter", "All cost centers"),
  )

  query = await captureEmployeeQuery(page, async () => {
    await page.getByTestId("table-pagination").getByRole("combobox").click()
    await page.getByRole("option", { name: "5", exact: true }).click()
  })
  expect(query.get("skip")).toBe("0")
  expect(query.get("limit")).toBe("5")
  await expect(page.getByTestId("employee-row")).toHaveCount(5)
  await expect(page.getByTestId("table-total-count")).toHaveText("6")
  await expect(employeeRow(page, `${prefix}-1`)).toBeVisible()
  await expect(employeeRow(page, `${prefix}-5`)).toBeVisible()
  await expect(employeeRow(page, `${prefix}-6`)).toHaveCount(0)

  query = await captureEmployeeQuery(page, async () => {
    await page.getByTestId("table-next-page").click()
  })
  expect(query.get("skip")).toBe("5")
  expect(query.get("limit")).toBe("5")
  await expect(page).toHaveURL(/[?&]page=2(?:&|$)/)
  await expect(employeeRow(page, `${prefix}-6`)).toBeVisible()
  await expect(employeeRow(page, `${prefix}-5`)).toHaveCount(0)

  await page.reload()
  await expect(page.getByTestId("employees-ready")).toBeVisible()
  await expect(employeeRow(page, `${prefix}-6`)).toBeVisible()
  await expect(page).toHaveURL(/[?&]pageSize=5(?:&|$)/)

  await captureEmployeeQuery(page, async () => {
    await page.goBack()
  })
  await expect(page).toHaveURL(/[?&]page=1(?:&|$)/)
  await expect(employeeRow(page, `${prefix}-1`)).toBeVisible()
  await captureEmployeeQuery(page, async () => {
    await page.goForward()
  })
  await expect(page).toHaveURL(/[?&]page=2(?:&|$)/)
  await expect(employeeRow(page, `${prefix}-6`)).toBeVisible()

  query = await captureEmployeeQuery(page, () =>
    page.getByTestId("employee-code-sort").click(),
  )
  expect(query.get("sort_by")).toBe("code")
  expect(query.get("sort_order")).toBe("desc")
  expect(query.get("skip")).toBe("0")
  await expect(employeeRow(page, `${prefix}-6`)).toBeVisible()
  await expect(employeeRow(page, `${prefix}-2`)).toBeVisible()
  await expect(employeeRow(page, `${prefix}-1`)).toHaveCount(0)

  await AdministrativeService.deactivateDepartment({
    path: { department_id: administrative.department.id },
    body: { version: administrative.department.version },
  })
  await CostCentersService.deactivateCostCenter({
    path: { cost_center_id: rootCostCenter.id },
    body: { version: rootCostCenter.version },
  })
  const deepLink =
    `/employees?company=${administrativeCompany.id}` +
    `&costCompany=${costCompany.id}` +
    `&department=${administrative.department.id}` +
    `&departmentScope=subtree&costCenter=${rootCostCenter.id}` +
    `&costCenterScope=current&page=1&pageSize=5&sortBy=code&sortOrder=desc`
  query = await captureEmployeeQuery(page, async () => {
    await page.goto(deepLink)
  })
  for (const [key, value] of Object.entries({
    company_id: administrativeCompany.id,
    cost_company_id: costCompany.id,
    department_id: administrative.department.id,
    department_scope: "subtree",
    cost_center_id: rootCostCenter.id,
    cost_center_scope: "current",
    skip: "0",
    limit: "5",
    sort_by: "code",
    sort_order: "desc",
  })) {
    expect(query.get(key)).toBe(value)
  }
  await expect(page.getByTestId("employee-filtered-count")).toHaveText(
    "3 matching",
  )
  await expect(page.getByTestId("employee-row")).toHaveCount(3)
  for (const index of [2, 4, 6]) {
    await expect(employeeRow(page, `${prefix}-${index}`)).toBeVisible()
  }
  await expect(page.getByTestId("employee-department-filter")).toContainText(
    "Inactive",
  )
  await expect(page.getByTestId("employee-cost-center-filter")).toContainText(
    "Inactive",
  )
  await expect(page.getByTestId("header-department-filter")).toContainText(
    administrative.department.code,
  )
  await expect(page.getByTestId("header-department-filter")).toContainText(
    "Include all descendants",
  )
  await expect(page.getByTestId("header-cost-center-filter")).toContainText(
    rootCostCenter.code,
  )
  await expect(page.getByTestId("header-cost-center-filter")).toContainText(
    "Current node only",
  )

  query = await captureEmployeeQuery(page, () =>
    selectOption(page, "employee-cost-center-scope", "Include all descendants"),
  )
  expect(query.get("cost_center_scope")).toBe("subtree")
  await expect(page.getByTestId("employee-filtered-count")).toHaveText(
    "6 matching",
  )
  await captureEmployeeQuery(page, async () => {
    await page.goBack()
  })
  await expect(page.getByTestId("employee-cost-center-scope")).toContainText(
    "Current node only",
  )
  await expect(page.getByTestId("employee-filtered-count")).toHaveText(
    "3 matching",
  )

  query = await captureEmployeeQuery(page, () =>
    selectOption(page, "employee-department-scope", "Current node only"),
  )
  expect(query.get("department_scope")).toBe("current")
  expect(query.get("cost_center_scope")).toBe("current")
  await expect(page.getByTestId("employee-filtered-count")).toHaveText(
    "2 matching",
  )
  for (const index of [4, 6]) {
    await expect(employeeRow(page, `${prefix}-${index}`)).toBeVisible()
  }

  await page.goto(`/positions?company=${otherAdministrativeCompany.id}`)
  await expect(page.getByTestId("positions-ready")).toBeVisible()
  await page.goto(deepLink)
  await expect(page.getByTestId("employees-ready")).toBeVisible()
  query = await captureEmployeeQuery(page, async () => {
    await page.getByTestId("reset-employee-filters").click()
  })
  expect(query.get("company_id")).toBeNull()
  expect(query.get("cost_company_id")).toBeNull()
  expect(query.get("department_id")).toBeNull()
  expect(query.get("cost_center_id")).toBeNull()
  expect(query.get("skip")).toBe("0")
  expect(query.get("limit")).toBe("10")
  await expect(page).toHaveURL("/employees")
  await expect(page.getByTestId("employee-filtered-count")).not.toHaveText(
    "3 matching",
  )
  await expect(page.getByTestId("header-administrative-filter")).toContainText(
    "All companies",
  )
  await expect(page.getByTestId("header-cost-filter")).toContainText(
    "All companies",
  )
  await captureEmployeeQuery(page, async () => {
    await page.goBack()
  })
  await expect(page).toHaveURL(deepLink)
  await expect(page.getByTestId("employee-filtered-count")).toHaveText(
    "3 matching",
  )
  await captureEmployeeQuery(page, async () => {
    await page.goForward()
  })
  await expect(page).toHaveURL("/employees")
  await expect(page.getByTestId("header-cost-filter")).toContainText(
    "All companies",
  )
  await page.getByRole("link", { name: "Positions", exact: true }).click()
  await expect(page).toHaveURL(
    `/positions?company=${otherAdministrativeCompany.id}`,
  )

  await page.getByRole("link", { name: "Employees", exact: true }).click()
  await expect(page).toHaveURL("/employees")
  await page.getByTestId("language-button").click()
  await page.getByTestId("language-zh").click()
  await expect(page.getByTestId("reset-employee-filters")).toHaveText(
    "重置员工筛选",
  )
  await expect(page.getByTestId("employee-filters")).toContainText(
    "所有条件按 AND 组合",
  )
})
