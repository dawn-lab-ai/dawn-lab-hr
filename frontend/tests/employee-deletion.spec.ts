import { expect, type Page, test } from "@playwright/test"
import { EmployeesService } from "../src/client"
import en from "../src/locales/en.json" with { type: "json" }
import zhCN from "../src/locales/zh-CN.json" with { type: "json" }
import {
  bootstrap,
  createAdministrativeAssignment,
  createCompany,
  employeeRow,
  onboardEmployee,
  showEmployees,
} from "./utils/employees.ts"
import { randomUserCode } from "./utils/random.ts"

test.use({ locale: "en-US" })

async function openEmployeeActions(page: Page, code: string) {
  await employeeRow(page, code).getByTestId("employee-actions-menu").click()
}

async function expectErrorToast(page: Page, message: string) {
  await expect(
    page.getByTestId("error-toast").filter({ hasText: message }),
  ).toBeVisible()
}

async function expectReadEmployeeNotFound(employeeId: string) {
  try {
    await EmployeesService.readEmployee({ path: { employee_id: employeeId } })
  } catch (error) {
    expect((error as { response?: { status?: number } }).response?.status).toBe(
      404,
    )
    return
  }
  throw new Error(`Employee ${employeeId} should no longer exist`)
}

test("a miscreated working employee can be deleted and stays gone after refresh", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`DE-A-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const employee = await onboardEmployee({
    code: `DE-EMP-${randomUserCode()}`,
    name: "Lin Lan",
    gender: null,
    status: "active",
    hire_date: "2026-01-01",
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })

  await page.goto("/employees")
  await showEmployees(page, company.id)
  const row = employeeRow(page, employee.code)
  await expect(row).toBeVisible()

  await openEmployeeActions(page, employee.code)
  await page.getByTestId("delete-employee").click()
  await expect(page.getByTestId("delete-employee-dialog")).toBeVisible()
  await page.getByTestId("cancel-delete-employee").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await expect(row).toBeVisible()

  await openEmployeeActions(page, employee.code)
  await page.getByTestId("delete-employee").click()
  await page.getByTestId("confirm-delete-employee").click()
  await expect(page.getByTestId("employee-deleted-toast")).toBeVisible()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await expect(employeeRow(page, employee.code)).toHaveCount(0)

  await page.reload()
  await expect(page.getByTestId("employees-ready")).toBeVisible()
  await expect(employeeRow(page, employee.code)).toHaveCount(0)
  await expectReadEmployeeNotFound(employee.id)
})

test("deletion is refused with a localized conflict while references exist", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`DE-R-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const supervisor = await onboardEmployee({
    code: `DE-SUP-${randomUserCode()}`,
    name: "Current Supervisor",
    gender: null,
    status: "active",
    hire_date: "2026-01-01",
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })
  await onboardEmployee({
    code: `DE-REP-${randomUserCode()}`,
    name: "Direct Report",
    gender: null,
    status: "active",
    hire_date: "2026-01-02",
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: supervisor.id,
    cost_center_id: null,
  })

  await page.goto("/employees")
  await showEmployees(page, company.id)
  await openEmployeeActions(page, supervisor.code)
  await page.getByTestId("delete-employee").click()
  await expect(page.getByTestId("delete-employee-dialog")).toBeVisible()
  await page.getByTestId("confirm-delete-employee").click()
  await expectErrorToast(page, en.errors.EMPLOYEE_DELETE_PROTECTED)
  await expect(page.getByTestId("employee-deleted-toast")).toHaveCount(0)
  // The dialog stays open on conflict; the operator cancels explicitly.
  await page.getByTestId("cancel-delete-employee").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)

  // Nothing changed: the supervisor and its report survive a refresh.
  await page.reload()
  await expect(page.getByTestId("employees-ready")).toBeVisible()
  await expect(employeeRow(page, supervisor.code)).toBeVisible()
  await expect(employeeRow(page, supervisor.code)).toContainText(
    en.employees.status.active,
  )
})

test("terminated employees offer no physical delete action", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`DE-T-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const employee = await onboardEmployee({
    code: `DE-TERM-${randomUserCode()}`,
    name: "Terminated Archive",
    gender: null,
    status: "active",
    hire_date: "2026-01-01",
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })
  const today = new Date().toISOString().slice(0, 10)
  await EmployeesService.terminateEmployee({
    path: { employee_id: employee.id },
    body: { termination_date: today, version: employee.version },
  })

  await page.goto("/employees")
  await showEmployees(page, company.id)
  const row = employeeRow(page, employee.code)
  await expect(row).toContainText(en.employees.status.terminated)

  await openEmployeeActions(page, employee.code)
  await expect(page.getByTestId("delete-employee")).toHaveCount(0)
  await expect(page.getByTestId("terminate-employee")).toHaveCount(0)
  await page.keyboard.press("Escape")
})

test("deletion wording follows the bilingual shell", async ({ page }) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`DE-L-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const employee = await onboardEmployee({
    code: `DE-LANG-${randomUserCode()}`,
    name: "Lin Lan",
    gender: null,
    status: "active",
    hire_date: "2026-01-01",
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })

  await page.goto("/employees")
  await showEmployees(page, company.id)
  await openEmployeeActions(page, employee.code)
  await expect(page.getByTestId("delete-employee")).toHaveText(
    en.employees.delete.title,
  )
  await page.getByTestId("delete-employee").click()
  await expect(page.getByTestId("delete-employee-dialog")).toContainText(
    en.employees.delete.confirm,
  )
  await page.keyboard.press("Escape")
  await expect(page.getByRole("dialog")).toHaveCount(0)

  await page.getByTestId("language-button").click()
  await page.getByTestId("language-zh").click()
  await openEmployeeActions(page, employee.code)
  await expect(page.getByTestId("delete-employee")).toHaveText(
    zhCN.employees.delete.title,
  )
  await page.getByTestId("delete-employee").click()
  await expect(page.getByTestId("delete-employee-dialog")).toContainText(
    zhCN.employees.delete.confirm,
  )
})
