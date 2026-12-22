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

async function openEmployeeRehire(page: Page, code: string) {
  await employeeRow(page, code).getByTestId("employee-actions-menu").click()
  await page.getByTestId("rehire-employee").click()
  await expect(page.getByTestId("rehire-employee-dialog")).toBeVisible()
}

async function selectTarget(
  page: Page,
  company: CompanyPublic,
  target: { department: DepartmentPublic; position: PositionPublic },
  supervisor?: EmployeePublic,
) {
  await selectOption(
    page,
    "rehire-company",
    `${company.code} · ${company.name}`,
  )
  await selectOption(
    page,
    "rehire-department",
    `${target.department.code} · ${target.department.name}`,
  )
  await selectOption(
    page,
    "rehire-position",
    `${target.position.code} · ${target.position.name}`,
  )
  if (supervisor) {
    await selectOption(
      page,
      "rehire-supervisor",
      `${supervisor.code} · ${supervisor.name}`,
    )
  }
}

test("rehire confirms complete new current values and preserves identity across refresh", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const sourceCompany = await createCompany(`RH-S-${randomUserCode()}`)
  const targetCompany = await createCompany(
    `RH-T-${randomUserCode()}`,
    "Xinglan Manufacturing",
  )
  const costCompany = await createCompany(`RH-C-${randomUserCode()}`)
  const source = await createAdministrativeAssignment(sourceCompany)
  const target = await createAdministrativeAssignment(targetCompany)
  const targetSupervisor = await onboardEmployee({
    code: `RH-SUP-${randomUserCode()}`,
    name: "Rehire Supervisor",
    gender: null,
    status: "active",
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
        code: `RH-COST-${randomUserCode()}`,
        name: "Rehire Cost",
        parent_id: null,
        sort_order: 0,
      },
    })
  ).data
  const onboarded = await onboardEmployee({
    code: `RH-EMP-${randomUserCode()}`,
    name: "Lin Lan",
    gender: "female",
    status: "active",
    hire_date: "2026-01-01",
    company_id: sourceCompany.id,
    department_id: source.department.id,
    position_id: source.position.id,
    supervisor_id: null,
    cost_center_id: costCenter.id,
  })
  const terminated = (
    await EmployeesService.terminateEmployee({
      path: { employee_id: onboarded.id },
      body: {
        termination_date: new Date().toISOString().slice(0, 10),
        version: onboarded.version,
      },
    })
  ).data
  expect(terminated.status).toBe("terminated")
  const _processingDate = new Date().toISOString().slice(0, 10)

  await page.goto("/employees")
  await showEmployees(page, sourceCompany.id)
  await openEmployeeRehire(page, onboarded.code)
  await expect(page.getByTestId("rehire-identity")).toContainText(
    onboarded.code,
  )
  // The cost choice stays unset until it is explicitly confirmed.
  await expect(page.getByTestId("rehire-kept-cost")).toHaveCount(0)
  await page.getByTestId("cancel-rehire-employee").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  expect(await readEmployee(onboarded.id)).toEqual(terminated)

  await openEmployeeRehire(page, onboarded.code)
  await selectOption(page, "rehire-status", en.employees.status.active)
  await page
    .getByTestId("rehire-hire-date-input")
    .fill(terminated.termination_date as string)
  await selectTarget(page, targetCompany, target, targetSupervisor)
  await selectOption(page, "rehire-cost-choice", en.employees.rehire.change)
  await selectOption(
    page,
    "rehire-cost-company",
    `${costCompany.code} · ${costCompany.name}`,
  )
  await selectOption(
    page,
    "rehire-cost-center",
    `${costCenter.code} · ${costCenter.name} (${en.administrative.active})`,
  )
  const requestPromise = page.waitForRequest(
    (request) =>
      request.method() === "POST" &&
      new URL(request.url()).pathname.endsWith(
        `/api/v1/employees/${onboarded.id}/rehire`,
      ),
  )
  await page.getByTestId("rehire-employee-submit").click()
  const request = await requestPromise
  expect(request.postDataJSON()).toEqual({
    status: "active",
    hire_date: terminated.termination_date,
    company_id: targetCompany.id,
    department_id: target.department.id,
    position_id: target.position.id,
    supervisor_id: targetSupervisor.id,
    cost_assignment: "change",
    cost_center_id: costCenter.id,
    version: terminated.version,
  })

  await expect(page.getByTestId("employee-rehired-toast")).toBeVisible()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await expect(employeeRow(page, onboarded.code)).toHaveCount(0)
  await showEmployees(page, targetCompany.id)
  const row = employeeRow(page, onboarded.code)
  await expect(row).toBeVisible()
  await expect(row).toContainText(target.department.name)
  await expect(row).toContainText(target.position.name)
  await expect(row).toContainText(targetSupervisor.code)
  await expect(row).toContainText(costCenter.code)

  const rehired = await readEmployee(onboarded.id)
  expect(rehired.id).toBe(onboarded.id)
  expect(rehired.code).toBe(onboarded.code)
  expect(rehired.name).toBe(onboarded.name)
  expect(rehired.gender).toBe(onboarded.gender)
  expect(rehired.status).toBe("active")
  expect(rehired.hire_date).toBe(terminated.termination_date)
  expect(rehired.termination_date).toBeNull()
  expect(rehired.company.id).toBe(targetCompany.id)
  expect(rehired.department.id).toBe(target.department.id)
  expect(rehired.position.id).toBe(target.position.id)
  expect(rehired.supervisor?.id).toBe(targetSupervisor.id)
  expect(rehired.cost_center?.id).toBe(costCenter.id)
  expect(rehired.cost_center?.company_id).toBe(costCompany.id)
  expect(rehired.version).toBe(terminated.version + 1)

  await row.getByTestId("view-employee").click()
  await expect(page.getByTestId("employee-detail-company")).toContainText(
    targetCompany.code,
  )
  await page.getByTestId("close-employee-detail").click()
  await page.reload()
  await showEmployees(page, targetCompany.id)
  await expect(employeeRow(page, onboarded.code)).toContainText(
    targetSupervisor.code,
  )
  expect(await readEmployee(onboarded.id)).toEqual(rehired)
})

test("deactivated kept cost center blocks rehire bilingually and preserves the snapshot", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const sourceCompany = await createCompany(`RK-S-${randomUserCode()}`)
  const targetCompany = await createCompany(`RK-T-${randomUserCode()}`)
  const costCompany = await createCompany(`RK-C-${randomUserCode()}`)
  const source = await createAdministrativeAssignment(sourceCompany)
  const target = await createAdministrativeAssignment(targetCompany)
  const costCenter = (
    await CostCentersService.createCostCenter({
      body: {
        company_id: costCompany.id,
        code: `RK-COST-${randomUserCode()}`,
        name: "Kept Cost",
        parent_id: null,
        sort_order: 0,
      },
    })
  ).data
  const onboarded = await onboardEmployee({
    code: `RK-EMP-${randomUserCode()}`,
    name: "Kept Cost Employee",
    gender: null,
    status: "active",
    hire_date: "2026-01-01",
    company_id: sourceCompany.id,
    department_id: source.department.id,
    position_id: source.position.id,
    supervisor_id: null,
    cost_center_id: costCenter.id,
  })

  // The named rehire entry exists for a terminated employee only.
  await page.goto("/employees")
  await showEmployees(page, sourceCompany.id)
  await employeeRow(page, onboarded.code)
    .getByTestId("employee-actions-menu")
    .click()
  await expect(page.getByTestId("rehire-employee")).toHaveCount(0)
  await page.keyboard.press("Escape")

  const terminated = (
    await EmployeesService.terminateEmployee({
      path: { employee_id: onboarded.id },
      body: {
        termination_date: new Date().toISOString().slice(0, 10),
        version: onboarded.version,
      },
    })
  ).data
  await CostCentersService.deactivateCostCenter({
    path: { cost_center_id: costCenter.id },
    body: { version: costCenter.version },
  })

  await page.goto("/employees")
  await showEmployees(page, sourceCompany.id)
  await openEmployeeRehire(page, onboarded.code)
  await selectTarget(page, targetCompany, target)
  await page
    .getByTestId("rehire-hire-date-input")
    .fill(terminated.termination_date as string)
  await selectOption(page, "rehire-cost-choice", en.employees.rehire.keep)
  await expect(page.getByTestId("rehire-kept-cost")).toContainText(
    costCenter.code,
  )
  await expect(page.getByTestId("rehire-kept-cost")).toContainText(
    en.administrative.inactive,
  )
  await expect(page.getByTestId("rehire-kept-cost-unavailable")).toContainText(
    en.employees.rehire.keptCostUnavailable,
  )
  await page.getByTestId("rehire-employee-submit").click()
  await expect(
    page
      .getByTestId("error-toast")
      .filter({ hasText: en.errors.EMPLOYEE_COST_CENTER_INACTIVE }),
  ).toBeVisible()
  await expect(page.getByTestId("rehire-employee-dialog")).toBeVisible()
  await expect(page.getByTestId("employee-rehired-toast")).toHaveCount(0)
  const afterFailure = await readEmployee(onboarded.id)
  // Only the embedded center availability moved with the parallel
  // deactivation; the frozen termination snapshot itself is untouched.
  expect(afterFailure).toEqual({
    ...terminated,
    cost_center: { ...terminated.cost_center, is_active: false },
  })
  await page.getByTestId("cancel-rehire-employee").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await page.reload()
  await showEmployees(page, sourceCompany.id)
  expect((await readEmployee(onboarded.id)).status).toBe("terminated")

  await page.getByTestId("language-button").click()
  await page.getByTestId("language-zh").click()
  await openEmployeeRehire(page, onboarded.code)
  await expect(page.getByTestId("rehire-employee-submit")).toHaveText(
    zhCN.employees.rehire.submit,
  )
  await selectTarget(page, targetCompany, target)
  await page
    .getByTestId("rehire-hire-date-input")
    .fill(terminated.termination_date as string)
  await selectOption(page, "rehire-cost-choice", zhCN.employees.rehire.keep)
  await expect(page.getByTestId("rehire-kept-cost-unavailable")).toContainText(
    zhCN.employees.rehire.keptCostUnavailable,
  )
  await page.getByTestId("rehire-employee-submit").click()
  await expect(
    page
      .getByTestId("error-toast")
      .filter({ hasText: zhCN.errors.EMPLOYEE_COST_CENTER_INACTIVE }),
  ).toBeVisible()
  await expect(page.getByTestId("rehire-employee-dialog")).toBeVisible()
  await page.getByTestId("cancel-rehire-employee").click()
  await page.reload()
  await showEmployees(page, sourceCompany.id)
  const preserved = await readEmployee(onboarded.id)
  expect(preserved).toEqual({
    ...terminated,
    cost_center: { ...terminated.cost_center, is_active: false },
  })
  await expect(employeeRow(page, onboarded.code)).toBeVisible()
})
