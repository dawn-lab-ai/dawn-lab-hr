import { expect, type Page, test } from "@playwright/test"
import { CostCentersService, EmployeesService } from "../src/client"
import en from "../src/locales/en.json" with { type: "json" }
import zhCN from "../src/locales/zh-CN.json" with { type: "json" }
import {
  bootstrap,
  createAdministrativeAssignment,
  createCompany,
  employeeRow,
  onboardEmployee,
  readEmployee,
  showEmployees,
} from "./utils/employees.ts"
import { randomUserCode } from "./utils/random.ts"

test.use({ locale: "en-US" })

async function openEmployeeTermination(page: Page, code: string) {
  await employeeRow(page, code).getByTestId("employee-actions-menu").click()
  await page.getByTestId("terminate-employee").click()
  await expect(page.getByTestId("terminate-employee-dialog")).toBeVisible()
}

test("termination freezes the snapshot, closes edit shortcuts, and persists across refresh", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`TE-A-${randomUserCode()}`)
  const costCompany = await createCompany(`TE-C-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const supervisor = await onboardEmployee({
    code: `TE-SUP-${randomUserCode()}`,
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
  const costCenter = (
    await CostCentersService.createCostCenter({
      body: {
        company_id: costCompany.id,
        code: `TE-COST-${randomUserCode()}`,
        name: "Frozen Cost",
        parent_id: null,
        sort_order: 0,
      },
    })
  ).data
  const today = new Date().toISOString().slice(0, 10)
  const employee = await onboardEmployee({
    code: `TE-EMP-${randomUserCode()}`,
    name: "Lin Lan",
    gender: "female",
    status: "active",
    hire_date: today,
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: supervisor.id,
    cost_center_id: costCenter.id,
  })
  const beforeDialog = await readEmployee(employee.id)

  await page.goto("/employees")
  await showEmployees(page, company.id)
  await openEmployeeTermination(page, employee.code)
  await page.getByTestId("cancel-terminate-employee").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  expect(await readEmployee(employee.id)).toEqual(beforeDialog)

  await openEmployeeTermination(page, employee.code)
  await page.getByTestId("employee-termination-date-input").fill(today)
  const requestPromise = page.waitForRequest(
    (request) =>
      request.method() === "POST" &&
      new URL(request.url()).pathname.endsWith(
        `/api/v1/employees/${employee.id}/terminate`,
      ),
  )
  await page.getByTestId("terminate-employee-submit").click()
  const request = await requestPromise
  expect(request.postDataJSON()).toEqual({
    termination_date: today,
    version: employee.version,
  })

  await expect(page.getByTestId("employee-terminated-toast")).toBeVisible()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  const row = employeeRow(page, employee.code)
  await expect(row).toContainText(en.employees.status.terminated)
  const terminated = await readEmployee(employee.id)
  expect(terminated.id).toBe(employee.id)
  expect(terminated.code).toBe(employee.code)
  expect(terminated.status).toBe("terminated")
  expect(terminated.hire_date).toBe(today)
  expect(terminated.termination_date).toBe(today)
  expect(terminated.company.id).toBe(company.id)
  expect(terminated.department.id).toBe(assignment.department.id)
  expect(terminated.position.id).toBe(assignment.position.id)
  expect(terminated.supervisor?.id).toBe(supervisor.id)
  expect(terminated.cost_center?.id).toBe(costCenter.id)
  expect(terminated.version).toBe(employee.version + 1)

  await row.getByTestId("view-employee").click()
  await expect(page.getByTestId("employee-termination-snapshot")).toBeVisible()
  await expect(page.getByTestId("employee-detail-termination-date")).toHaveText(
    today,
  )
  await expect(page.getByTestId("employee-detail-company")).toContainText(
    company.code,
  )
  await expect(page.getByTestId("employee-detail-department")).toContainText(
    assignment.department.code,
  )
  await expect(page.getByTestId("employee-detail-position")).toContainText(
    assignment.position.code,
  )
  await expect(page.getByTestId("employee-detail-supervisor")).toContainText(
    supervisor.code,
  )
  await expect(page.getByTestId("employee-detail-cost-center")).toContainText(
    costCenter.code,
  )
  await page.getByTestId("close-employee-detail").click()

  await page.reload()
  await showEmployees(page, company.id)
  expect(await readEmployee(employee.id)).toEqual(terminated)
  const persistedRow = employeeRow(page, employee.code)
  await persistedRow.getByTestId("employee-actions-menu").click()
  await expect(page.getByTestId("terminate-employee")).toHaveCount(0)
  await expect(page.getByTestId("transfer-employee")).toHaveCount(0)
  await page.getByTestId("edit-employee").click()
  await expect(page.getByTestId("edit-employee-dialog")).toBeVisible()
  await expect(page.getByTestId("edit-employee-name-input")).toBeVisible()
  for (const testId of [
    "edit-employee-department",
    "edit-employee-position",
    "edit-employee-supervisor",
    "edit-employee-cost-company",
    "edit-employee-cost-center",
  ]) {
    await expect(page.getByTestId(testId)).toHaveCount(0)
  }
  await expect(page.getByTestId("edit-employee-frozen-snapshot")).toBeVisible()
  await page.getByTestId("cancel-edit-employee").click()
})

test("termination date failures are bilingual, preserve drafts, and never change the employee", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`TD-A-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const employee = await onboardEmployee({
    code: `TD-EMP-${randomUserCode()}`,
    name: "Date Boundary",
    gender: null,
    status: "probation",
    hire_date: "2026-02-03",
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })
  const before = await readEmployee(employee.id)

  await page.goto("/employees")
  await showEmployees(page, company.id)
  await openEmployeeTermination(page, employee.code)
  let terminationRequests = 0
  page.on("request", (request) => {
    if (
      request.method() === "POST" &&
      new URL(request.url()).pathname.endsWith(
        `/api/v1/employees/${employee.id}/terminate`,
      )
    ) {
      terminationRequests += 1
    }
  })
  await page.getByTestId("terminate-employee-submit").click()
  await expect(
    page
      .getByTestId("terminate-employee-dialog")
      .getByText(en.employees.terminate.dateRequired, { exact: true }),
  ).toBeVisible()
  expect(terminationRequests).toBe(0)

  await page.getByTestId("employee-termination-date-input").fill("2026-02-02")
  await page.getByTestId("terminate-employee-submit").click()
  await expect(
    page
      .getByTestId("error-toast")
      .filter({ hasText: en.errors.EMPLOYEE_TERMINATION_DATE_BEFORE_HIRE }),
  ).toBeVisible()
  await expect(page.getByTestId("terminate-employee-dialog")).toBeVisible()
  await expect(page.getByTestId("employee-termination-date-input")).toHaveValue(
    "2026-02-02",
  )
  expect(await readEmployee(employee.id)).toEqual(before)
  await page.getByTestId("cancel-terminate-employee").click()

  await page.getByTestId("language-button").click()
  await page.getByTestId("language-zh").click()
  await openEmployeeTermination(page, employee.code)
  const tomorrow = new Date(Date.now() + 86_400_000).toISOString().slice(0, 10)
  await page.getByTestId("employee-termination-date-input").fill(tomorrow)
  await page.getByTestId("terminate-employee-submit").click()
  await expect(
    page
      .getByTestId("error-toast")
      .filter({ hasText: zhCN.errors.EMPLOYEE_TERMINATION_DATE_IN_FUTURE }),
  ).toBeVisible()
  await expect(page.getByTestId("employee-termination-date-input")).toHaveValue(
    tomorrow,
  )
  await expect(page.getByTestId("employee-terminated-toast")).toHaveCount(0)
  expect(await readEmployee(employee.id)).toEqual(before)
})

test("handover conflict is bilingual and succeeds only after an independent handover", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`TH-A-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const employee = await onboardEmployee({
    code: `TH-EMP-${randomUserCode()}`,
    name: "Handover Manager",
    gender: null,
    status: "active",
    hire_date: "2026-01-01",
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })
  const report = await onboardEmployee({
    code: `TH-REPORT-${randomUserCode()}`,
    name: "Current Direct Report",
    gender: null,
    status: "probation",
    hire_date: "2026-01-02",
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: employee.id,
    cost_center_id: null,
  })
  const before = await readEmployee(employee.id)
  const today = new Date().toISOString().slice(0, 10)

  await page.goto("/employees")
  await showEmployees(page, company.id)
  await openEmployeeTermination(page, employee.code)
  await page.getByTestId("employee-termination-date-input").fill(today)
  await page.getByTestId("terminate-employee-submit").click()
  await expect(
    page
      .getByTestId("error-toast")
      .filter({ hasText: en.errors.EMPLOYEE_HANDOVER_INCOMPLETE }),
  ).toBeVisible()
  await expect(page.getByTestId("terminate-employee-dialog")).toBeVisible()
  await expect(page.getByTestId("employee-termination-date-input")).toHaveValue(
    today,
  )
  expect(await readEmployee(employee.id)).toEqual(before)
  expect((await readEmployee(report.id)).supervisor?.id).toBe(employee.id)
  await page.getByTestId("cancel-terminate-employee").click()

  await page.getByTestId("language-button").click()
  await page.getByTestId("language-zh").click()
  await openEmployeeTermination(page, employee.code)
  await page.getByTestId("employee-termination-date-input").fill(today)
  await page.getByTestId("terminate-employee-submit").click()
  await expect(
    page
      .getByTestId("error-toast")
      .filter({ hasText: zhCN.errors.EMPLOYEE_HANDOVER_INCOMPLETE }),
  ).toBeVisible()
  expect(await readEmployee(employee.id)).toEqual(before)
  expect((await readEmployee(report.id)).supervisor?.id).toBe(employee.id)

  const handedOver = await EmployeesService.updateEmployee({
    path: { employee_id: report.id },
    body: { supervisor_id: null, version: report.version },
  })
  expect(handedOver.data.supervisor).toBeNull()
  await page.getByTestId("terminate-employee-submit").click()
  await expect(
    page
      .getByTestId("employee-terminated-toast")
      .filter({ hasText: zhCN.employees.terminate.toast }),
  ).toBeVisible()
  const terminated = await readEmployee(employee.id)
  expect(terminated.status).toBe("terminated")
  expect(terminated.version).toBe(employee.version + 1)
  expect((await readEmployee(report.id)).supervisor).toBeNull()
})

test("stale termination shows a conflict and retries with the latest version and unassigned snapshot", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`TC-A-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const employee = await onboardEmployee({
    code: `TC-EMP-${randomUserCode()}`,
    name: "Before Concurrent Edit",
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

  await page.goto("/employees")
  await showEmployees(page, company.id)
  await openEmployeeTermination(page, employee.code)
  await page.getByTestId("employee-termination-date-input").fill(today)
  await EmployeesService.updateEmployee({
    path: { employee_id: employee.id },
    body: { name: "Concurrent Current Name", version: employee.version },
  })
  await page.getByTestId("terminate-employee-submit").click()
  await expect(
    page
      .getByTestId("error-toast")
      .filter({ hasText: en.errors.EMPLOYEE_VERSION_CONFLICT }),
  ).toBeVisible()
  await expect(page.getByTestId("terminate-employee-dialog")).toBeVisible()
  await expect(page.getByTestId("employee-termination-date-input")).toHaveValue(
    today,
  )
  expect((await readEmployee(employee.id)).status).toBe("active")
  await page.getByTestId("cancel-terminate-employee").click()
  const row = employeeRow(page, employee.code)
  await expect(row).toContainText("Concurrent Current Name")
  const concurrent = await readEmployee(employee.id)
  expect(concurrent.version).toBe(employee.version + 1)

  await page.getByTestId("language-button").click()
  await page.getByTestId("language-zh").click()
  await openEmployeeTermination(page, employee.code)
  await page.getByTestId("employee-termination-date-input").fill(today)
  await page.getByTestId("terminate-employee-submit").click()
  await expect(
    page
      .getByTestId("employee-terminated-toast")
      .filter({ hasText: zhCN.employees.terminate.toast }),
  ).toBeVisible()
  const terminated = await readEmployee(employee.id)
  expect(terminated.name).toBe("Concurrent Current Name")
  expect(terminated.status).toBe("terminated")
  expect(terminated.cost_center).toBeNull()
  expect(terminated.version).toBe(concurrent.version + 1)
  await row.getByTestId("view-employee").click()
  await expect(page.getByTestId("employee-detail-cost-center")).toHaveText(
    zhCN.employees.unassigned,
  )
  await page.getByTestId("close-employee-detail").click()
  await page.reload()
  await showEmployees(page, company.id)
  expect(await readEmployee(employee.id)).toEqual(terminated)
})
