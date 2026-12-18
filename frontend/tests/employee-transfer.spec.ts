import { expect, type Page, test } from "@playwright/test"
import {
  type CompanyPublic,
  CostCentersService,
  type DepartmentPublic,
  type EmployeePublic,
  EmployeesService,
  type PositionPublic,
} from "../src/client"
import en from "../src/locales/en.json" with { type: "json" }
import zhCN from "../src/locales/zh-CN.json" with { type: "json" }
import {
  bootstrap,
  createAdministrativeAssignment,
  createCompany,
  employeeRow,
  onboardEmployee,
  readEmployee,
  selectOption,
  showEmployees,
} from "./utils/employees.ts"
import { randomUserCode } from "./utils/random.ts"

test.use({ locale: "en-US" })

async function openEmployeeTransfer(page: Page, code: string) {
  await employeeRow(page, code).getByTestId("employee-actions-menu").click()
  await page.getByTestId("transfer-employee").click()
  await expect(page.getByTestId("transfer-employee-dialog")).toBeVisible()
}

async function selectTarget(
  page: Page,
  company: CompanyPublic,
  target: { department: DepartmentPublic; position: PositionPublic },
  supervisor?: EmployeePublic,
) {
  await selectOption(
    page,
    "transfer-company",
    `${company.code} · ${company.name}`,
  )
  await selectOption(
    page,
    "transfer-department",
    `${target.department.code} · ${target.department.name}`,
  )
  await selectOption(
    page,
    "transfer-position",
    `${target.position.code} · ${target.position.name}`,
  )
  if (supervisor) {
    await selectOption(
      page,
      "transfer-supervisor",
      `${supervisor.code} · ${supervisor.name}`,
    )
  }
}

test("cross-company transfer preserves identity and disabled cost assignment across refresh", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const sourceCompany = await createCompany(`TR-S-${randomUserCode()}`)
  const targetCompany = await createCompany(
    `TR-T-${randomUserCode()}`,
    "Xinglan Manufacturing",
  )
  const costCompany = await createCompany(`TR-C-${randomUserCode()}`)
  const source = await createAdministrativeAssignment(sourceCompany)
  const target = await createAdministrativeAssignment(targetCompany)
  const targetSupervisor = await onboardEmployee({
    code: `TR-SUP-${randomUserCode()}`,
    name: "Target Supervisor",
    gender: null,
    status: "probation",
    hire_date: "2026-01-01",
    company_id: targetCompany.id,
    department_id: target.department.id,
    position_id: target.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })
  const costCenter = (
    await CostCentersService.createCostCenter({
      body: {
        company_id: costCompany.id,
        code: `TR-COST-${randomUserCode()}`,
        name: "Independent Cost",
        parent_id: null,
        sort_order: 0,
      },
    })
  ).data
  const employee = await onboardEmployee({
    code: `TR-EMP-${randomUserCode()}`,
    name: "Lin Lan",
    gender: "female",
    status: "active",
    hire_date: "2026-02-03",
    company_id: sourceCompany.id,
    department_id: source.department.id,
    position_id: source.position.id,
    supervisor_id: null,
    cost_center_id: costCenter.id,
  })
  await CostCentersService.deactivateCostCenter({
    path: { cost_center_id: costCenter.id },
    body: { version: costCenter.version },
  })
  const beforeDialog = await readEmployee(employee.id)

  await page.goto("/employees")
  await showEmployees(page, sourceCompany.id)
  await openEmployeeTransfer(page, employee.code)
  await page.getByTestId("cancel-transfer-employee").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  expect(await readEmployee(employee.id)).toEqual(beforeDialog)

  await openEmployeeTransfer(page, employee.code)
  const dialog = page.getByTestId("transfer-employee-dialog")
  await expect(
    dialog.getByRole("combobox", {
      name: en.employees.form.costCenterLabel,
      exact: true,
    }),
  ).toHaveCount(0)
  await expect(page.getByTestId("transfer-preservation-hint")).toContainText(
    en.employees.transfer.preservationHint,
  )
  await selectTarget(page, targetCompany, target, targetSupervisor)
  const requestPromise = page.waitForRequest(
    (request) =>
      request.method() === "POST" &&
      new URL(request.url()).pathname.endsWith(
        `/api/v1/employees/${employee.id}/transfer`,
      ),
  )
  await page.getByTestId("transfer-employee-submit").click()
  const request = await requestPromise
  expect(request.postDataJSON()).toEqual({
    company_id: targetCompany.id,
    department_id: target.department.id,
    position_id: target.position.id,
    supervisor_id: targetSupervisor.id,
    version: employee.version,
  })

  await expect(page.getByTestId("employee-transferred-toast")).toBeVisible()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await expect(employeeRow(page, employee.code)).toHaveCount(0)
  await showEmployees(page, targetCompany.id)
  const row = employeeRow(page, employee.code)
  await expect(row).toBeVisible()
  await expect(row).toContainText(target.department.name)
  await expect(row).toContainText(target.position.name)
  await expect(row).toContainText(targetSupervisor.code)
  await expect(row).toContainText(costCenter.code)

  const transferred = await readEmployee(employee.id)
  expect(transferred.id).toBe(employee.id)
  expect(transferred.code).toBe(employee.code)
  expect(transferred.name).toBe(employee.name)
  expect(transferred.gender).toBe(employee.gender)
  expect(transferred.status).toBe("active")
  expect(transferred.hire_date).toBe(employee.hire_date)
  expect(transferred.termination_date).toBeNull()
  expect(transferred.company.id).toBe(targetCompany.id)
  expect(transferred.department.id).toBe(target.department.id)
  expect(transferred.position.id).toBe(target.position.id)
  expect(transferred.supervisor?.id).toBe(targetSupervisor.id)
  expect(transferred.cost_center?.id).toBe(costCenter.id)
  expect(transferred.cost_center?.company_id).toBe(costCompany.id)
  expect(transferred.cost_center?.is_active).toBe(false)
  expect(transferred.version).toBe(employee.version + 1)

  await row.getByTestId("view-employee").click()
  await expect(page.getByTestId("employee-detail-company")).toContainText(
    targetCompany.code,
  )
  await expect(page.getByTestId("employee-detail-cost-center")).toContainText(
    costCenter.code,
  )
  await expect(page.getByTestId("employee-detail-cost-center")).toContainText(
    en.administrative.inactive,
  )
  await page.getByTestId("close-employee-detail").click()
  await page.reload()
  await showEmployees(page, targetCompany.id)
  await expect(employeeRow(page, employee.code)).toContainText(
    targetSupervisor.code,
  )
  expect(await readEmployee(employee.id)).toEqual(transferred)
})

test("handover failure is bilingual and never partially transfers or clears reports", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const sourceCompany = await createCompany(`TH-S-${randomUserCode()}`)
  const targetCompany = await createCompany(`TH-T-${randomUserCode()}`)
  const source = await createAdministrativeAssignment(sourceCompany)
  const target = await createAdministrativeAssignment(targetCompany)
  const employee = await onboardEmployee({
    code: `TH-EMP-${randomUserCode()}`,
    name: "Handover Manager",
    gender: null,
    status: "active",
    hire_date: "2026-01-01",
    company_id: sourceCompany.id,
    department_id: source.department.id,
    position_id: source.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })
  const report = await onboardEmployee({
    code: `TH-REPORT-${randomUserCode()}`,
    name: "Current Direct Report",
    gender: null,
    status: "probation",
    hire_date: "2026-01-02",
    company_id: sourceCompany.id,
    department_id: source.department.id,
    position_id: source.position.id,
    supervisor_id: employee.id,
    cost_center_id: null,
  })
  const before = await readEmployee(employee.id)

  await page.goto("/employees")
  await showEmployees(page, sourceCompany.id)
  await openEmployeeTransfer(page, employee.code)
  await selectTarget(page, targetCompany, target)
  await page.getByTestId("transfer-employee-submit").click()
  await expect(
    page
      .getByTestId("error-toast")
      .filter({ hasText: en.errors.EMPLOYEE_HANDOVER_INCOMPLETE }),
  ).toBeVisible()
  await expect(page.getByTestId("transfer-employee-dialog")).toBeVisible()
  await expect(page.getByTestId("transfer-department")).toContainText(
    target.department.code,
  )
  await expect(page.getByTestId("employee-transferred-toast")).toHaveCount(0)
  expect(await readEmployee(employee.id)).toEqual(before)
  expect((await readEmployee(report.id)).supervisor?.id).toBe(employee.id)
  await page.getByTestId("cancel-transfer-employee").click()

  await page.getByTestId("language-button").click()
  await page.getByTestId("language-zh").click()
  await openEmployeeTransfer(page, employee.code)
  await expect(page.getByTestId("transfer-employee-submit")).toHaveText(
    zhCN.employees.transfer.submit,
  )
  await selectTarget(page, targetCompany, target)
  await page.getByTestId("transfer-employee-submit").click()
  await expect(
    page
      .getByTestId("error-toast")
      .filter({ hasText: zhCN.errors.EMPLOYEE_HANDOVER_INCOMPLETE }),
  ).toBeVisible()
  await page.getByTestId("cancel-transfer-employee").click()
  await page.reload()
  await showEmployees(page, sourceCompany.id)
  await expect(employeeRow(page, employee.code)).toContainText(
    source.department.name,
  )
  expect(await readEmployee(employee.id)).toEqual(before)
  expect((await readEmployee(report.id)).supervisor?.id).toBe(employee.id)
})

test("stale transfer shows conflict, refreshes current view, and retries with latest version", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const sourceCompany = await createCompany(`TC-S-${randomUserCode()}`)
  const targetCompany = await createCompany(`TC-T-${randomUserCode()}`)
  const source = await createAdministrativeAssignment(sourceCompany)
  const target = await createAdministrativeAssignment(targetCompany)
  const employee = await onboardEmployee({
    code: `TC-EMP-${randomUserCode()}`,
    name: "Before Concurrent Edit",
    gender: null,
    status: "active",
    hire_date: "2026-01-01",
    company_id: sourceCompany.id,
    department_id: source.department.id,
    position_id: source.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })

  await page.goto("/employees")
  await showEmployees(page, sourceCompany.id)
  await openEmployeeTransfer(page, employee.code)
  await selectTarget(page, targetCompany, target)
  await EmployeesService.updateEmployee({
    path: { employee_id: employee.id },
    body: { name: "Concurrent Current Name", version: employee.version },
  })
  await page.getByTestId("transfer-employee-submit").click()
  await expect(
    page
      .getByTestId("error-toast")
      .filter({ hasText: en.errors.EMPLOYEE_VERSION_CONFLICT }),
  ).toBeVisible()
  await expect(page.getByTestId("transfer-employee-dialog")).toBeVisible()
  await expect(page.getByTestId("transfer-department")).toContainText(
    target.department.code,
  )
  await expect(page.getByTestId("employee-transferred-toast")).toHaveCount(0)
  await page.getByTestId("cancel-transfer-employee").click()
  const row = employeeRow(page, employee.code)
  await expect(row).toContainText("Concurrent Current Name")
  const concurrent = await readEmployee(employee.id)
  expect(concurrent.company.id).toBe(sourceCompany.id)
  expect(concurrent.version).toBe(employee.version + 1)

  await page.getByTestId("language-button").click()
  await page.getByTestId("language-zh").click()
  await openEmployeeTransfer(page, employee.code)
  await selectTarget(page, targetCompany, target)
  await page.getByTestId("transfer-employee-submit").click()
  await expect(
    page
      .getByTestId("employee-transferred-toast")
      .filter({ hasText: zhCN.employees.transfer.toast }),
  ).toBeVisible()
  await showEmployees(page, targetCompany.id)
  await expect(employeeRow(page, employee.code)).toContainText(
    "Concurrent Current Name",
  )
  const transferred = await readEmployee(employee.id)
  expect(transferred.company.id).toBe(targetCompany.id)
  expect(transferred.name).toBe("Concurrent Current Name")
  expect(transferred.version).toBe(concurrent.version + 1)
  await page.reload()
  await showEmployees(page, targetCompany.id)
  await expect(employeeRow(page, employee.code)).toContainText(
    target.department.name,
  )
})
