import { expect, test } from "@playwright/test"
import {
  type CompanyPublic,
  CostCentersService,
  EmployeesService,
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

test.use({ locale: "zh-CN" })

async function createCostCenter(
  company: CompanyPublic,
  code: string,
  name = "远川成本",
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

async function onboardWorkingEmployee(
  homeCompany: CompanyPublic,
  assignment: { department: { id: string }; position: { id: string } },
  code: string,
  costCenterId: string | null,
) {
  return onboardEmployee({
    code,
    name: "林岚",
    gender: null,
    status: "probation",
    hire_date: "2026-01-01",
    company_id: homeCompany.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: null,
    cost_center_id: costCenterId,
  })
}

async function openBatchMigration(page: import("@playwright/test").Page) {
  await page.getByTestId("migrate-employee-cost").click()
  await expect(page.getByTestId("migrate-employee-cost-dialog")).toBeVisible()
}

async function expectErrorToast(page: Page, message: string) {
  await expect(
    page.getByTestId("error-toast").filter({ hasText: message }),
  ).toBeVisible()
}

test("batch migration moves only the selected working employees and persists", async ({
  page,
}) => {
  await bootstrap(page)
  const homeCompany = await createCompany(`BATCH-HOME-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(homeCompany)
  const foreignCompany = await createCompany(
    `BATCH-FOREIGN-${randomUserCode()}`,
    "远川贸易",
  )
  const source = await createCostCenter(
    homeCompany,
    `BATCH-SRC-${randomUserCode()}`,
  )
  const target = await createCostCenter(
    foreignCompany,
    `BATCH-DST-${randomUserCode()}`,
    "远川制造成本",
  )
  const firstCode = `EMP-BATCH-${randomUserCode()}`
  const secondCode = `EMP-BATCH-${randomUserCode()}`
  const bystanderCode = `EMP-BATCH-${randomUserCode()}`
  const first = await onboardWorkingEmployee(
    homeCompany,
    assignment,
    firstCode,
    source.id,
  )
  await onboardWorkingEmployee(homeCompany, assignment, secondCode, source.id)
  const bystander = await onboardWorkingEmployee(
    homeCompany,
    assignment,
    bystanderCode,
    source.id,
  )

  await page.goto("/employees")
  await showEmployees(page, homeCompany.id)
  await employeeRow(page, firstCode).getByTestId("employee-select").click()
  await employeeRow(page, secondCode).getByTestId("employee-select").click()

  await openBatchMigration(page)
  const selectionSummary = page.getByTestId("migrate-cost-selection-codes")
  await expect(selectionSummary).toContainText(firstCode)
  await expect(selectionSummary).toContainText(secondCode)
  await selectOption(
    page,
    "migrate-cost-company",
    `${foreignCompany.code} · ${foreignCompany.name}`,
  )
  await selectOption(
    page,
    "migrate-cost-target",
    `${target.code} · ${target.name} (${zhCN.administrative.active})`,
  )
  await page.getByTestId("confirm-migrate-employee-cost").click()
  await expect(page.getByTestId("employee-cost-migrated-toast")).toBeVisible()
  await expect(employeeRow(page, firstCode)).toContainText(
    `${target.code} · ${target.name}`,
  )
  await expect(employeeRow(page, secondCode)).toContainText(
    `${target.code} · ${target.name}`,
  )
  await expect(employeeRow(page, bystanderCode)).toContainText(
    `${source.code} · ${source.name}`,
  )
  await expect(page.getByTestId("migrate-employee-cost")).toHaveCount(0)

  await page.reload()
  await showEmployees(page, homeCompany.id)
  await expect(employeeRow(page, firstCode)).toContainText(
    `${target.code} · ${target.name}`,
  )
  await expect(employeeRow(page, bystanderCode)).toContainText(
    `${source.code} · ${source.name}`,
  )

  const firstAfter = await readEmployee(first.id)
  expect(firstAfter.cost_center?.company_id).toBe(foreignCompany.id)
  expect(firstAfter.version).toBe(first.version + 1)
  const bystanderAfter = await readEmployee(bystander.id)
  expect(bystanderAfter.cost_center?.id).toBe(source.id)
  expect(bystanderAfter.version).toBe(bystander.version)
})

test("batch migration supports unassigned targets, cancellation, and whole-batch conflicts", async ({
  page,
}) => {
  await bootstrap(page)
  const homeCompany = await createCompany(`BATCH-NA-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(homeCompany)
  const source = await createCostCenter(
    homeCompany,
    `BATCH-NA-SRC-${randomUserCode()}`,
  )
  const target = await createCostCenter(
    homeCompany,
    `BATCH-NA-DST-${randomUserCode()}`,
  )
  const firstCode = `EMP-BNA-${randomUserCode()}`
  const secondCode = `EMP-BNA-${randomUserCode()}`
  const first = await onboardWorkingEmployee(
    homeCompany,
    assignment,
    firstCode,
    source.id,
  )
  const second = await onboardWorkingEmployee(
    homeCompany,
    assignment,
    secondCode,
    source.id,
  )

  await page.goto("/employees")
  await showEmployees(page, homeCompany.id)
  await employeeRow(page, firstCode).getByTestId("employee-select").click()
  await employeeRow(page, secondCode).getByTestId("employee-select").click()

  await openBatchMigration(page)
  await selectOption(
    page,
    "migrate-cost-company",
    `${homeCompany.code} · ${homeCompany.name}`,
  )
  await selectOption(
    page,
    "migrate-cost-target",
    `${target.code} · ${target.name} (${zhCN.administrative.active})`,
  )
  // A parallel deactivation invalidates the chosen target before submitting.
  await CostCentersService.deactivateCostCenter({
    path: { cost_center_id: target.id },
    body: { version: target.version },
  })
  await page.getByTestId("confirm-migrate-employee-cost").click()
  await expectErrorToast(page, zhCN.errors.EMPLOYEE_COST_CENTER_INACTIVE)
  await expect(employeeRow(page, firstCode)).toContainText(
    `${source.code} · ${source.name}`,
  )
  await expect(employeeRow(page, secondCode)).toContainText(
    `${source.code} · ${source.name}`,
  )
  await page.getByTestId("cancel-migrate-employee-cost").click()
  await expect(page.getByTestId("migrate-employee-cost-dialog")).toHaveCount(0)
  await expect(employeeRow(page, firstCode)).toContainText(
    `${source.code} · ${source.name}`,
  )

  await openBatchMigration(page)
  await page.getByTestId("confirm-migrate-employee-cost").click()
  await expect(page.getByTestId("employee-cost-migrated-toast")).toBeVisible()
  await expect(employeeRow(page, firstCode)).toContainText(
    zhCN.employees.unassigned,
  )
  await page.reload()
  await showEmployees(page, homeCompany.id)
  await expect(employeeRow(page, secondCode)).toContainText(
    zhCN.employees.unassigned,
  )

  const firstAfter = await readEmployee(first.id)
  expect(firstAfter.cost_center).toBeNull()
  const secondAfter = await readEmployee(second.id)
  expect(secondAfter.cost_center).toBeNull()
})

test("batch migration copy exists in Chinese and English", async ({ page }) => {
  await bootstrap(page)
  const homeCompany = await createCompany(`BATCH-I18N-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(homeCompany)
  const source = await createCostCenter(
    homeCompany,
    `BATCH-I18N-SRC-${randomUserCode()}`,
  )
  const code = `EMP-BI18N-${randomUserCode()}`
  await onboardWorkingEmployee(homeCompany, assignment, code, source.id)

  await page.goto("/employees")
  await showEmployees(page, homeCompany.id)
  await employeeRow(page, code).getByTestId("employee-select").click()
  await expect(page.getByTestId("migrate-employee-cost")).toHaveText(
    zhCN.employees.migrateCost.title,
  )
  await openBatchMigration(page)
  await expect(page.getByTestId("migrate-cost-selection")).toContainText(
    zhCN.employees.migrateCost.selectedLabel.replace("{{count}}", "1"),
  )
  await expect(page.getByTestId("migrate-employee-cost-dialog")).toContainText(
    zhCN.employees.migrateCost.hint,
  )
  await expect(page.getByTestId("confirm-migrate-employee-cost")).toHaveText(
    zhCN.employees.migrateCost.submit,
  )
  await page.keyboard.press("Escape")
  await expect(page.getByTestId("migrate-employee-cost-dialog")).toHaveCount(0)

  await page.getByTestId("language-button").click()
  await page.getByTestId("language-en").click()
  await expect(page.getByTestId("employee-list-title")).toHaveText(
    en.employees.list.title,
  )
  await expect(page.getByTestId("migrate-employee-cost")).toHaveText(
    en.employees.migrateCost.title,
  )
  await openBatchMigration(page)
  await expect(page.getByTestId("migrate-employee-cost-dialog")).toContainText(
    en.employees.migrateCost.hint,
  )
  await expect(page.getByTestId("confirm-migrate-employee-cost")).toHaveText(
    en.employees.migrateCost.submit,
  )
})

test("stale batch selections show a stable conflict without partial migration", async ({
  page,
}) => {
  await bootstrap(page)
  const homeCompany = await createCompany(`BATCH-STALE-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(homeCompany)
  const source = await createCostCenter(
    homeCompany,
    `BATCH-STALE-SRC-${randomUserCode()}`,
  )
  const target = await createCostCenter(
    homeCompany,
    `BATCH-STALE-DST-${randomUserCode()}`,
  )
  const firstCode = `EMP-BSTALE-${randomUserCode()}`
  const secondCode = `EMP-BSTALE-${randomUserCode()}`
  const first = await onboardWorkingEmployee(
    homeCompany,
    assignment,
    firstCode,
    source.id,
  )
  await onboardWorkingEmployee(homeCompany, assignment, secondCode, source.id)

  await page.goto("/employees")
  await showEmployees(page, homeCompany.id)
  await employeeRow(page, firstCode).getByTestId("employee-select").click()
  await employeeRow(page, secondCode).getByTestId("employee-select").click()
  await openBatchMigration(page)
  await selectOption(
    page,
    "migrate-cost-company",
    `${homeCompany.code} · ${homeCompany.name}`,
  )
  await selectOption(
    page,
    "migrate-cost-target",
    `${target.code} · ${target.name} (${zhCN.administrative.active})`,
  )
  // A parallel edit invalidates the selection while the dialog is open.
  await EmployeesService.updateEmployee({
    path: { employee_id: first.id },
    body: { name: "并发改名", version: first.version },
  })
  await page.getByTestId("confirm-migrate-employee-cost").click()
  await expectErrorToast(page, zhCN.errors.EMPLOYEE_VERSION_CONFLICT)
  await expect(employeeRow(page, firstCode)).toContainText(
    `${source.code} · ${source.name}`,
  )
  await expect(employeeRow(page, secondCode)).toContainText(
    `${source.code} · ${source.name}`,
  )
  await page.getByTestId("cancel-migrate-employee-cost").click()
})

test("terminated employees cannot be selected for batch migration", async ({
  page,
}) => {
  await bootstrap(page)
  const homeCompany = await createCompany(`BATCH-TERM-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(homeCompany)
  const source = await createCostCenter(
    homeCompany,
    `BATCH-TERM-SRC-${randomUserCode()}`,
  )
  const code = `EMP-BTERM-${randomUserCode()}`
  const employee = await onboardWorkingEmployee(
    homeCompany,
    assignment,
    code,
    source.id,
  )
  await EmployeesService.terminateEmployee({
    path: { employee_id: employee.id },
    body: {
      termination_date: new Date().toISOString().slice(0, 10),
      version: employee.version,
    },
  })

  await page.goto("/employees")
  await showEmployees(page, homeCompany.id)
  await expect(
    employeeRow(page, code).getByTestId("employee-select"),
  ).toBeDisabled()
  await expect(page.getByTestId("migrate-employee-cost")).toHaveCount(0)
})

test("batch migration error codes are translated in both locales", () => {
  const codes = [
    "EMPLOYEE_NOT_FOUND",
    "EMPLOYEE_VERSION_CONFLICT",
    "EMPLOYEE_NOT_WORKING",
    "EMPLOYEE_COST_CENTER_INACTIVE",
    "EMPLOYEE_CONSTRAINT_CONFLICT",
    "COST_CENTER_NOT_FOUND",
    "ADMIN_ORG_COMPANY_INACTIVE",
  ] as const
  for (const code of codes) {
    expect(zhCN.errors[code]).toBeTruthy()
    expect(en.errors[code]).toBeTruthy()
    expect(zhCN.errors[code]).not.toBe(en.errors[code])
  }
})
