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
  readEmployee,
  selectOption,
  showEmployees,
} from "./utils/employees.ts"
import { randomUserCode } from "./utils/random.ts"

test.use({ locale: "en-US" })

async function openEmployeeMenu(page: Page, code: string) {
  await employeeRow(page, code).getByTestId("employee-actions-menu").click()
}

async function openDialog(page: Page, code: string, testId: string) {
  await openEmployeeMenu(page, code)
  await page.getByTestId(testId).click()
}

test("code correction updates the current code and persists across refresh", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`TC-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const employee = await onboardEmployee({
    code: `TC-EMP-${randomUserCode()}`,
    name: "Lin Lan",
    gender: "female",
    status: "active",
    hire_date: "2026-01-01",
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })
  const beforeDialog = await readEmployee(employee.id)

  await page.goto("/employees")
  await showEmployees(page, company.id)

  await openDialog(page, employee.code, "correct-employee-code")
  await expect(page.getByTestId("correct-employee-code-dialog")).toBeVisible()
  await page.getByTestId("cancel-correct-employee-code").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  expect(await readEmployee(employee.id)).toEqual(beforeDialog)

  const correctedCode = `TC-FIXED-${randomUserCode()}`
  await openDialog(page, employee.code, "correct-employee-code")
  await page.getByTestId("correct-employee-code-input").fill(correctedCode)
  const requestPromise = page.waitForRequest(
    (request) =>
      request.method() === "POST" &&
      new URL(request.url()).pathname.endsWith(
        `/api/v1/employees/${employee.id}/correct-code`,
      ),
  )
  await page.getByTestId("correct-employee-code-submit").click()
  const request = await requestPromise
  expect(request.postDataJSON()).toEqual({
    code: correctedCode,
    version: employee.version,
  })

  await expect(page.getByTestId("employee-code-corrected-toast")).toBeVisible({
    timeout: 15_000,
  })
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await expect(employeeRow(page, correctedCode)).toBeVisible()

  await page.reload()
  await showEmployees(page, company.id)
  const corrected = await readEmployee(employee.id)
  expect(corrected.code).toBe(correctedCode)
  expect(corrected.id).toBe(employee.id)
  expect(corrected.status).toBe("active")
  expect(corrected.hire_date).toBe("2026-01-01")
  expect(corrected.company.id).toBe(company.id)
  expect(corrected.department.id).toBe(assignment.department.id)
  expect(corrected.position.id).toBe(assignment.position.id)
  expect(corrected.version).toBe(employee.version + 1)
  await expect(employeeRow(page, correctedCode)).toBeVisible()
  await expect(employeeRow(page, employee.code)).toHaveCount(0)
})

test("code correction stays available after termination and rejects occupied codes", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`TC-T-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const today = new Date().toISOString().slice(0, 10)
  const survivor = await onboardEmployee({
    code: `TC-KEEP-${randomUserCode()}`,
    name: "Current Employee",
    gender: null,
    status: "active",
    hire_date: today,
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })
  const employee = await onboardEmployee({
    code: `TC-GONE-${randomUserCode()}`,
    name: "Departed Employee",
    gender: null,
    status: "active",
    hire_date: today,
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })
  await EmployeesService.terminateEmployee({
    path: { employee_id: employee.id },
    body: { termination_date: today, version: employee.version },
  })

  await page.goto("/employees")
  await showEmployees(page, company.id)

  await openDialog(page, employee.code, "correct-employee-code")
  await expect(page.getByTestId("correct-employee-code-dialog")).toBeVisible()
  await page.getByTestId("correct-employee-code-input").fill(survivor.code)
  await page.getByTestId("correct-employee-code-submit").click()

  await expect(page.getByText(en.errors.EMPLOYEE_CODE_CONFLICT)).toBeVisible()
  const unchanged = await readEmployee(employee.id)
  expect(unchanged.code).toBe(employee.code)
  expect(unchanged.version).toBe(employee.version + 1)
  await page.getByTestId("cancel-correct-employee-code").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await page.reload()
  await showEmployees(page, company.id)
  await expect(employeeRow(page, employee.code)).toBeVisible()
})

test("date correction keeps the working termination date empty and persists", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`TD-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const employee = await onboardEmployee({
    code: `TD-EMP-${randomUserCode()}`,
    name: "Lin Lan",
    gender: null,
    status: "probation",
    hire_date: "2026-01-01",
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })

  await page.goto("/employees")
  await showEmployees(page, company.id)

  await openDialog(page, employee.code, "correct-employee-dates")
  await expect(page.getByTestId("correct-employee-dates-dialog")).toBeVisible()
  await expect(
    page.getByTestId("correct-employee-hire-date-input"),
  ).toBeVisible()
  await expect(
    page.getByTestId("correct-employee-termination-date-input"),
  ).toHaveCount(0)
  await page.getByTestId("cancel-correct-employee-dates").click()

  await openDialog(page, employee.code, "correct-employee-dates")
  await page.getByTestId("correct-employee-hire-date-input").fill("2026-01-05")
  const requestPromise = page.waitForRequest(
    (request) =>
      request.method() === "POST" &&
      new URL(request.url()).pathname.endsWith(
        `/api/v1/employees/${employee.id}/correct-dates`,
      ),
  )
  await page.getByTestId("correct-employee-dates-submit").click()
  const request = await requestPromise
  expect(request.postDataJSON()).toEqual({
    hire_date: "2026-01-05",
    version: employee.version,
  })

  await expect(page.getByTestId("employee-dates-corrected-toast")).toBeVisible({
    timeout: 15_000,
  })
  const corrected = await readEmployee(employee.id)
  expect(corrected.hire_date).toBe("2026-01-05")
  expect(corrected.termination_date).toBeNull()
  expect(corrected.status).toBe("probation")

  await page.reload()
  await showEmployees(page, company.id)
  const persisted = await readEmployee(employee.id)
  expect(persisted.hire_date).toBe("2026-01-05")
  expect(persisted.termination_date).toBeNull()
  await expect(employeeRow(page, employee.code)).toBeVisible()
})

test("date correction validates the terminated segment and rolls back failures", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`TD-T-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const today = new Date().toISOString().slice(0, 10)
  const employee = await onboardEmployee({
    code: `TD-GONE-${randomUserCode()}`,
    name: "Departed Employee",
    gender: null,
    status: "active",
    hire_date: "2026-01-01",
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })
  await EmployeesService.terminateEmployee({
    path: { employee_id: employee.id },
    body: { termination_date: today, version: employee.version },
  })
  const terminated = await readEmployee(employee.id)

  await page.goto("/employees")
  await showEmployees(page, company.id)

  await openDialog(page, employee.code, "correct-employee-dates")
  await expect(
    page.getByTestId("correct-employee-termination-date-input"),
  ).toBeVisible()
  await page.getByTestId("correct-employee-hire-date-input").fill("2026-01-01")
  await page
    .getByTestId("correct-employee-termination-date-input")
    .fill("2999-01-01")
  await page.getByTestId("correct-employee-dates-submit").click()

  await expect(
    page.getByText(en.errors.EMPLOYEE_TERMINATION_DATE_IN_FUTURE),
  ).toBeVisible()
  const unchanged = await readEmployee(employee.id)
  expect(unchanged.hire_date).toBe("2026-01-01")
  expect(unchanged.termination_date).toBe(today)
  expect(unchanged.version).toBe(terminated.version)

  await page.getByTestId("correct-employee-hire-date-input").fill("2026-02-01")
  await page.getByTestId("correct-employee-termination-date-input").fill(today)
  await page.getByTestId("correct-employee-dates-submit").click()
  await expect(page.getByTestId("employee-dates-corrected-toast")).toBeVisible({
    timeout: 15_000,
  })
  const corrected = await readEmployee(employee.id)
  expect(corrected.hire_date).toBe("2026-02-01")
  expect(corrected.termination_date).toBe(today)

  await page.reload()
  await showEmployees(page, company.id)
  const persisted = await readEmployee(employee.id)
  expect(persisted.hire_date).toBe("2026-02-01")
  expect(persisted.version).toBe(terminated.version + 1)
})

test("snapshot correction can vacate the supervisor and persists across refresh", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`TS-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const supervisor = await onboardEmployee({
    code: `TS-SUP-${randomUserCode()}`,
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
  const today = new Date().toISOString().slice(0, 10)
  const employee = await onboardEmployee({
    code: `TS-EMP-${randomUserCode()}`,
    name: "Lin Lan",
    gender: null,
    status: "active",
    hire_date: today,
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: supervisor.id,
    cost_center_id: null,
  })
  await EmployeesService.terminateEmployee({
    path: { employee_id: employee.id },
    body: { termination_date: today, version: employee.version },
  })

  await page.goto("/employees")
  await showEmployees(page, company.id)

  await openDialog(page, employee.code, "correct-employee-snapshot")
  await expect(
    page.getByTestId("correct-employee-snapshot-dialog"),
  ).toBeVisible()
  await page.getByTestId("cancel-correct-employee-snapshot").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)

  await openDialog(page, employee.code, "correct-employee-snapshot")
  await selectOption(
    page,
    "correct-snapshot-supervisor",
    en.employees.correctSnapshot.vacantSupervisor,
  )
  const requestPromise = page.waitForRequest(
    (request) =>
      request.method() === "POST" &&
      new URL(request.url()).pathname.endsWith(
        `/api/v1/employees/${employee.id}/correct-snapshot`,
      ),
  )
  await page.getByTestId("correct-employee-snapshot-submit").click()
  const request = await requestPromise
  expect(request.postDataJSON()).toEqual({
    supervisor_id: null,
    version: employee.version + 1,
  })

  await expect(
    page.getByTestId("employee-snapshot-corrected-toast"),
  ).toBeVisible({ timeout: 15_000 })
  const corrected = await readEmployee(employee.id)
  expect(corrected.supervisor).toBeNull()
  expect(corrected.status).toBe("terminated")
  expect(corrected.company.id).toBe(company.id)
  expect(corrected.department.id).toBe(assignment.department.id)

  await page.reload()
  await showEmployees(page, company.id)
  const persisted = await readEmployee(employee.id)
  expect(persisted.supervisor).toBeNull()
  await expect(employeeRow(page, employee.code)).toBeVisible()
})

test("snapshot correction accepts another terminated employee and rolls back conflicts", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`TS-M-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const otherCompany = await createCompany(`TS-MO-${randomUserCode()}`)
  const otherAssignment = await createAdministrativeAssignment(otherCompany)
  const today = new Date().toISOString().slice(0, 10)

  const onboardTerminated = async (
    targetAssignment: Awaited<
      ReturnType<typeof createAdministrativeAssignment>
    >,
    targetCompany: Awaited<ReturnType<typeof createCompany>>,
    code: string,
  ) => {
    const created = await onboardEmployee({
      code,
      name: "Departed Employee",
      gender: null,
      status: "active",
      hire_date: today,
      company_id: targetCompany.id,
      department_id: targetAssignment.department.id,
      position_id: targetAssignment.position.id,
      supervisor_id: null,
      cost_center_id: null,
    })
    await EmployeesService.terminateEmployee({
      path: { employee_id: created.id },
      body: { termination_date: today, version: created.version },
    })
    return readEmployee(created.id)
  }

  const first = await onboardTerminated(
    assignment,
    company,
    `TS-A-${randomUserCode()}`,
  )
  const second = await onboardTerminated(
    otherAssignment,
    otherCompany,
    `TS-B-${randomUserCode()}`,
  )

  await page.goto("/employees")
  await showEmployees(page, otherCompany.id)

  // A snapshot supervisor may be any existing employee, including a
  // terminated one from another company.
  await openDialog(page, second.code, "correct-employee-snapshot")
  await selectOption(
    page,
    "correct-snapshot-supervisor",
    `${first.code} · Departed Employee (Terminated)`,
  )
  await page.getByTestId("correct-employee-snapshot-submit").click()
  await expect(
    page.getByTestId("employee-snapshot-corrected-toast"),
  ).toBeVisible({ timeout: 15_000 })
  const linked = await readEmployee(second.id)
  expect(linked.supervisor?.id).toBe(first.id)

  await page.reload()
  await showEmployees(page, otherCompany.id)

  // A concurrent change invalidates the open dialog's version; the server
  // rejects the correction and nothing is partially applied.
  await openDialog(page, second.code, "correct-employee-snapshot")
  await selectOption(
    page,
    "correct-snapshot-supervisor",
    en.employees.correctSnapshot.vacantSupervisor,
  )
  const concurrent = await EmployeesService.correctEmployeeCode({
    path: { employee_id: second.id },
    body: { code: `TS-B-RENAMED-${randomUserCode()}`, version: linked.version },
  })
  await page.getByTestId("correct-employee-snapshot-submit").click()
  await expect(
    page.getByText(en.errors.EMPLOYEE_VERSION_CONFLICT),
  ).toBeVisible()
  const afterConflict = await readEmployee(second.id)
  expect(afterConflict.code).toBe(concurrent.data.code)
  expect(afterConflict.supervisor?.id).toBe(first.id)
  expect(afterConflict.version).toBe(linked.version + 1)
  await page.getByTestId("cancel-correct-employee-snapshot").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
})

test("snapshot correction entry stays exclusive to terminated employees", async ({
  page,
}) => {
  test.setTimeout(90_000)
  await bootstrap(page)
  const company = await createCompany(`TS-W-${randomUserCode()}`)
  const assignment = await createAdministrativeAssignment(company)
  const employee = await onboardEmployee({
    code: `TS-WORK-${randomUserCode()}`,
    name: "Lin Lan",
    gender: null,
    status: "probation",
    hire_date: "2026-01-01",
    company_id: company.id,
    department_id: assignment.department.id,
    position_id: assignment.position.id,
    supervisor_id: null,
    cost_center_id: null,
  })

  await page.goto("/employees")
  await showEmployees(page, company.id)

  await openEmployeeMenu(page, employee.code)
  await expect(page.getByTestId("correct-employee-code")).toBeVisible()
  await expect(page.getByTestId("correct-employee-dates")).toBeVisible()
  await expect(page.getByTestId("correct-employee-snapshot")).toHaveCount(0)
  await page.keyboard.press("Escape")
})

test.describe("with the Chinese interface", () => {
  test.use({ locale: "zh-CN" })

  test("correction dialogs follow the Chinese interface", async ({ page }) => {
    test.setTimeout(90_000)
    await bootstrap(page)
    const company = await createCompany(`TZ-${randomUserCode()}`)
    const assignment = await createAdministrativeAssignment(company)
    const employee = await onboardEmployee({
      code: `TZ-EMP-${randomUserCode()}`,
      name: "林岚",
      gender: null,
      status: "probation",
      hire_date: "2026-01-01",
      company_id: company.id,
      department_id: assignment.department.id,
      position_id: assignment.position.id,
      supervisor_id: null,
      cost_center_id: null,
    })

    await page.goto("/employees")
    await showEmployees(page, company.id)

    await openDialog(page, employee.code, "correct-employee-code")
    await expect(page.getByRole("dialog")).toContainText(
      zhCN.employees.correctCode.title,
    )
    await expect(page.getByRole("dialog")).toContainText(
      zhCN.employees.correctCode.submit,
    )
    await page.keyboard.press("Escape")

    await openDialog(page, employee.code, "correct-employee-dates")
    await expect(page.getByRole("dialog")).toContainText(
      zhCN.employees.correctDates.title,
    )
    await expect(page.getByRole("dialog")).toContainText(
      zhCN.employees.correctDates.hint,
    )
  })
})
