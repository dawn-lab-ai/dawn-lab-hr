import { expect, type Page } from "@playwright/test"
import {
  AdministrativeService,
  type CompanyPublic,
  type EmployeeCreate,
  EmployeesService,
  PositionsService,
} from "../../src/client"
import { client } from "../../src/client/client.gen"
import { randomUserCode } from "./random.ts"

const apiUrl = process.env.VITE_API_URL ?? "http://localhost:8000"

export async function bootstrap(page: Page) {
  await page.goto("/")
  await expect(page.getByTestId("header-brand")).toBeVisible()
  const token = await page.evaluate(() => localStorage.getItem("access_token"))
  expect(token).toBeTruthy()
  client.setConfig({ baseURL: apiUrl, auth: () => token ?? "" })
}

export async function createCompany(
  code: string,
  name = "Yuanchuan Technology",
) {
  return (await AdministrativeService.createCompany({ body: { code, name } }))
    .data
}

export async function createAdministrativeAssignment(company: CompanyPublic) {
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

export async function onboardEmployee(body: EmployeeCreate) {
  return (await EmployeesService.onboardEmployee({ body })).data
}

export async function readEmployee(employeeId: string) {
  return (
    await EmployeesService.readEmployee({ path: { employee_id: employeeId } })
  ).data
}

export async function selectOption(
  page: Page,
  triggerTestId: string,
  name: string,
) {
  await page.getByTestId(triggerTestId).click()
  await page.getByRole("option", { name, exact: true }).click()
}

export function employeeRow(page: Page, code: string) {
  return page.locator(
    `[data-testid="employee-row"][data-employee-code="${code}"]`,
  )
}

export async function showEmployees(page: Page, companyId: string) {
  const url = new URL(page.url())
  if (url.searchParams.get("company") !== companyId) {
    url.searchParams.set("company", companyId)
    url.searchParams.delete("page")
    await page.goto(`${url.pathname}${url.search}`)
  }
  await expect(page.getByTestId("employees-ready")).toBeVisible({
    timeout: 15_000,
  })
  const pagination = page.getByTestId("table-pagination")
  if (await pagination.isVisible()) {
    await pagination.getByRole("combobox").click()
    await page.getByRole("option", { name: "50", exact: true }).click()
  }
}
