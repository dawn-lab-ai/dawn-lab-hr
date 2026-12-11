import { expect, type Page, test } from "@playwright/test"
import en from "../src/locales/en.json" with { type: "json" }
import zhCN from "../src/locales/zh-CN.json" with { type: "json" }
import { randomUserCode } from "./utils/random.ts"

test.use({ locale: "zh-CN" })

async function showFiftyCompanies(page: Page) {
  await expect(page.getByRole("table")).toBeVisible()
  const pageSize = page.getByRole("combobox")
  if (await pageSize.count()) {
    await pageSize.click()
    await page.getByRole("option", { name: "50", exact: true }).click()
  }
}

test("An operator creates a company and sees it after refresh", async ({
  page,
}) => {
  const code = randomUserCode()
  const name = "远川科技"

  await page.goto("/administrative")
  await expect(page.getByTestId("header-brand")).toBeVisible()
  await expect(page.getByTestId("business-breadcrumb")).toContainText(
    zhCN.nav.administrative,
  )
  await expect(
    page.getByRole("heading", { name: zhCN.administrative.title, level: 1 }),
  ).toBeVisible()
  await showFiftyCompanies(page)

  await page.getByTestId("add-company").click()
  await page.getByTestId("company-code-input").fill(code)
  await page.getByTestId("company-name-input").fill(name)
  await page.getByTestId("save-company").click()

  await expect(page.getByTestId("company-created-toast")).toBeVisible()
  await expect(page.getByRole("dialog")).not.toBeVisible()
  await showFiftyCompanies(page)
  const companyRow = page.getByRole("row").filter({ hasText: code })
  await expect(companyRow).toContainText(name)

  await page.reload()
  await showFiftyCompanies(page)
  await expect(page.getByRole("row").filter({ hasText: code })).toContainText(
    name,
  )
})

test("Company creation preserves zero-width characters", async ({ page }) => {
  const identifier = randomUserCode()
  const code = `\uFEFF${identifier}\uFEFF`

  await page.goto("/administrative")
  await showFiftyCompanies(page)
  await page.getByTestId("add-company").click()
  await page.getByTestId("company-code-input").fill(code)
  await page.getByTestId("company-name-input").fill("远川科技")
  await page.getByTestId("save-company").click()

  await expect(page.getByTestId("company-created-toast")).toBeVisible()
  await expect(page.getByRole("dialog")).not.toBeVisible()
  await showFiftyCompanies(page)
  const row = page.getByRole("row").filter({ hasText: identifier })
  expect(await row.getByTestId("company-code-cell").textContent()).toBe(code)
})

test("Cancelling company creation does not modify the list", async ({
  page,
}) => {
  const code = randomUserCode()

  await page.goto("/administrative")
  await page.getByTestId("add-company").click()
  await page.getByTestId("company-code-input").fill(code)
  await page.getByTestId("company-name-input").fill("星澜制造")
  await page.getByTestId("cancel-create-company").click()

  await expect(page.getByRole("dialog")).not.toBeVisible()
  await expect(page.getByRole("row").filter({ hasText: code })).toHaveCount(0)
})

test("A duplicate comparison key shows a localized conflict", async ({
  page,
}) => {
  const code = randomUserCode()

  await page.goto("/administrative")
  await showFiftyCompanies(page)
  await page.getByTestId("add-company").click()
  await page.getByTestId("company-code-input").fill(code)
  await page.getByTestId("company-name-input").fill("远川科技")
  await page.getByTestId("save-company").click()
  await expect(page.getByTestId("company-created-toast")).toBeVisible()
  await expect(page.getByRole("dialog")).not.toBeVisible()
  await showFiftyCompanies(page)

  await page.getByTestId("add-company").click()
  await page.getByTestId("company-code-input").fill(code.toUpperCase())
  await page.getByTestId("company-name-input").fill("星澜制造")
  await page.getByTestId("save-company").click()

  await expect(page.getByTestId("error-toast")).toContainText(
    zhCN.errors.ADMIN_ORG_COMPANY_CODE_CONFLICT,
  )
  await expect(page.getByRole("dialog")).toBeVisible()
  await page.getByTestId("cancel-create-company").click()
  await expect(page.getByRole("row").filter({ hasText: code })).toHaveCount(1)
})

test("Navigation, forms, and theme follow the existing bilingual shell", async ({
  page,
}) => {
  await page.goto("/")
  await page
    .getByRole("link", { name: zhCN.nav.administrative, exact: true })
    .click()
  await expect(page).toHaveURL("/administrative")
  await expect(page.getByTestId("business-breadcrumb")).toContainText(
    zhCN.nav.foundation,
  )

  await page.getByTestId("language-button").click()
  await page.getByTestId("language-en").click()

  await expect(
    page.getByRole("heading", { name: en.administrative.title, level: 1 }),
  ).toBeVisible()
  await expect(page).toHaveTitle(en.administrative.headTitle)
  await expect(page.getByTestId("add-company")).toHaveText(
    en.administrative.add.title,
  )
  await expect(page.getByRole("columnheader").first()).toHaveText(
    en.administrative.columnCode,
  )

  await page.getByTestId("add-company").click()
  await page.getByTestId("company-code-input").focus()
  await page.getByTestId("company-code-input").blur()
  await expect(
    page.getByText(en.administrative.form.codeRequired),
  ).toBeVisible()
  await page.getByTestId("cancel-create-company").click()

  await page.getByTestId("theme-button").click()
  await page.getByTestId("dark-mode").click()
  await expect(page.locator("html")).toHaveClass(/dark/)
  await expect(page.getByTestId("dark-mode")).not.toBeVisible()
  await page.getByTestId("theme-button").click()
  await page.getByTestId("light-mode").click()
  await expect(page.locator("html")).toHaveClass(/light/)
})

test("Company empty state follows the shared table convention", async ({
  page,
}) => {
  await page.route("**/api/v1/administrative/companies/*", (route) =>
    route.fulfill({
      contentType: "application/json",
      body: JSON.stringify({ data: [], count: 0 }),
    }),
  )
  await page.goto("/administrative")

  await expect(page.getByText(zhCN.common.noResults)).toBeVisible()
})

test("Company loading state uses localized skeleton table headings", async ({
  page,
}) => {
  await page.route("**/api/v1/administrative/companies/*", () => {})
  await page.goto("/administrative")

  const loading = page.getByTestId("companies-loading")
  await expect(loading).toBeVisible()
  await expect(loading.getByRole("columnheader").first()).toHaveText(
    zhCN.administrative.columnCode,
  )
  await expect(loading.locator("[data-slot='skeleton']").first()).toBeVisible()
})

test.describe("Company authentication", () => {
  test.use({ storageState: { cookies: [], origins: [] } })

  test("Unauthenticated operators are redirected to login", async ({
    page,
  }) => {
    await page.goto("/administrative")
    await expect(page).toHaveURL("/login")
    await expect(page.getByTestId("login-submit")).toBeVisible()
  })
})
