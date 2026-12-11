import { expect, type Page, test } from "@playwright/test"
import { AdministrativeService } from "../src/client"
import { client } from "../src/client/client.gen"
import en from "../src/locales/en.json" with { type: "json" }
import zhCN from "../src/locales/zh-CN.json" with { type: "json" }
import { randomUserCode } from "./utils/random.ts"

test.use({ locale: "zh-CN" })

const apiUrl = process.env.VITE_API_URL ?? "http://localhost:8000"

async function showFiftyCompanies(page: Page) {
  await expect(page.getByTestId("companies-ready")).toBeVisible()
  const pageSize = page.getByTestId("table-pagination").getByRole("combobox")
  if (await pageSize.count()) {
    await pageSize.click()
    await page.getByRole("option", { name: "50", exact: true }).click()
    await expect(page.getByRole("listbox")).toHaveCount(0)
  }
}

async function createCompany(page: Page, code: string, name = "远川科技") {
  await showFiftyCompanies(page)
  await page.getByTestId("add-company").click()
  await page.getByTestId("company-code-input").fill(code)
  await page.getByTestId("company-name-input").fill(name)
  await page.getByTestId("save-company").click()
  await expect(page.getByTestId("company-created-toast")).toBeVisible()
  await expect(page.getByRole("dialog")).not.toBeVisible()
  await showFiftyCompanies(page)
}

async function companyRow(page: Page, code: string) {
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await expect(page.getByTestId("companies-ready")).toBeVisible()
  const row = page.getByRole("row").filter({ hasText: code })
  const firstPage = page.getByTestId("table-first-page")
  if ((await firstPage.count()) && (await firstPage.isEnabled())) {
    await firstPage.click()
  }
  for (let pageIndex = 0; pageIndex < 100; pageIndex += 1) {
    if (await row.count()) return row
    const nextPage = page.getByTestId("table-next-page")
    if (!(await nextPage.count()) || !(await nextPage.isEnabled())) break
    await nextPage.click()
  }
  return row
}

async function configureGeneratedApiClient(page: Page) {
  const token = await page.evaluate(() => localStorage.getItem("access_token"))
  expect(token).toBeTruthy()
  client.setConfig({ baseURL: apiUrl, auth: () => token ?? "" })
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
  const row = await companyRow(page, code)
  await expect(row).toContainText(name)

  await page.reload()
  await showFiftyCompanies(page)
  await expect(await companyRow(page, code)).toContainText(name)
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
  const row = await companyRow(page, identifier)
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
  await expect(await companyRow(page, code)).toHaveCount(1)
})

test("Company edit supports cancel, saves the current view, and persists", async ({
  page,
}) => {
  const code = randomUserCode()
  await page.goto("/administrative")
  await createCompany(page, code)
  const row = await companyRow(page, code)

  await row.getByTestId("company-actions").click()
  await page.getByTestId("edit-company").click()
  await page.getByTestId("edit-company-name-input").fill("星澜制造")
  await page.getByTestId("cancel-edit-company").click()
  await expect(page.getByRole("dialog")).not.toBeVisible()
  await expect(row).toContainText("远川科技")

  await row.getByTestId("company-actions").click()
  await page.getByTestId("edit-company").click()
  await page.getByTestId("edit-company-name-input").fill("星澜制造")
  await page.getByTestId("save-edit-company").click()
  await expect(page.getByTestId("company-updated-toast")).toBeVisible()
  await expect(page.getByRole("dialog")).not.toBeVisible()
  await expect(row).toContainText("星澜制造")
  await expect(row).toContainText(code)

  await page.reload()
  await showFiftyCompanies(page)
  await expect(await companyRow(page, code)).toContainText("星澜制造")
})

test("Company code correction is separate, cancellable, and persistent", async ({
  page,
}) => {
  const code = randomUserCode()
  const correctedCode = `FIX-${randomUserCode()}`
  await page.goto("/administrative")
  await createCompany(page, code)
  const originalRow = await companyRow(page, code)

  await originalRow.getByTestId("company-actions").click()
  await page.getByTestId("correct-company-code").click()
  await page.getByTestId("company-code-correction-input").fill(correctedCode)
  await page.getByTestId("cancel-correct-company-code").click()
  await expect(page.getByRole("dialog")).not.toBeVisible()
  await expect(originalRow).toContainText(code)

  await originalRow.getByTestId("company-actions").click()
  await page.getByTestId("correct-company-code").click()
  await page.getByTestId("company-code-correction-input").fill(correctedCode)
  await page.getByTestId("save-company-code").click()
  await expect(page.getByTestId("company-code-corrected-toast")).toBeVisible()
  await expect(page.getByRole("dialog")).not.toBeVisible()
  const correctedRow = await companyRow(page, correctedCode)
  await expect(correctedRow).toContainText("远川科技")
  await expect(await companyRow(page, code)).toHaveCount(0)

  await page.reload()
  await showFiftyCompanies(page)
  await expect(await companyRow(page, correctedCode)).toContainText("远川科技")
})

test("Company deactivation and reactivation require confirmation and persist", async ({
  page,
}) => {
  const code = randomUserCode()
  await page.goto("/administrative")
  await createCompany(page, code)
  const row = await companyRow(page, code)
  await expect(row).toContainText(zhCN.administrative.active)

  await row.getByTestId("company-actions").click()
  await page.getByTestId("deactivate-company").click()
  await expect(page.getByRole("dialog")).toContainText(
    zhCN.administrative.deactivate.description,
  )
  await page.getByTestId("cancel-deactivate-company").click()
  await expect(row).toContainText(zhCN.administrative.active)

  await row.getByTestId("company-actions").click()
  await page.getByTestId("deactivate-company").click()
  await page.getByTestId("confirm-deactivate-company").click()
  await expect(page.getByTestId("company-deactivated-toast")).toBeVisible()
  await expect(row).toContainText(zhCN.administrative.inactive)
  await page.reload()
  await showFiftyCompanies(page)
  await expect(await companyRow(page, code)).toContainText(
    zhCN.administrative.inactive,
  )

  await row.getByTestId("company-actions").click()
  await page.getByTestId("reactivate-company").click()
  await page.getByTestId("cancel-reactivate-company").click()
  await expect(row).toContainText(zhCN.administrative.inactive)

  await row.getByTestId("company-actions").click()
  await page.getByTestId("reactivate-company").click()
  await page.getByTestId("confirm-reactivate-company").click()
  await expect(page.getByTestId("company-reactivated-toast")).toBeVisible()
  await expect(row).toContainText(zhCN.administrative.active)
  await page.reload()
  await showFiftyCompanies(page)
  await expect(await companyRow(page, code)).toContainText(
    zhCN.administrative.active,
  )
})

test("Company deletion is confirmed, cancellable, persistent, and reserves code", async ({
  page,
}) => {
  const code = randomUserCode()
  await page.goto("/administrative")
  await createCompany(page, code)
  const row = await companyRow(page, code)

  await row.getByTestId("company-actions").click()
  await page.getByTestId("delete-company").click()
  await expect(page.getByRole("dialog")).toContainText(
    zhCN.administrative.delete.description,
  )
  await page.getByTestId("cancel-delete-company").click()
  await expect(row).toBeVisible()

  await row.getByTestId("company-actions").click()
  await page.getByTestId("delete-company").click()
  await page.getByTestId("confirm-delete-company").click()
  await expect(page.getByTestId("company-deleted-toast")).toBeVisible()
  await expect(row).toHaveCount(0)
  await page.reload()
  await showFiftyCompanies(page)
  await expect(await companyRow(page, code)).toHaveCount(0)

  await page.getByTestId("add-company").click()
  await page.getByTestId("company-code-input").fill(code)
  await page.getByTestId("company-name-input").fill("星澜制造")
  await page.getByTestId("save-company").click()
  await expect(page.getByTestId("error-toast")).toContainText(
    zhCN.errors.ADMIN_ORG_COMPANY_CODE_CONFLICT,
  )
  await page.getByTestId("cancel-create-company").click()
})

test("Deleting the only row on the last page returns to populated results", async ({
  page,
}) => {
  page.on("pageerror", (error) => {
    throw error
  })
  await page.goto("/administrative")
  await configureGeneratedApiClient(page)
  let companyCount = (await AdministrativeService.readCompanies()).data.count
  while (companyCount === 0 || companyCount % 50 !== 0) {
    await AdministrativeService.createCompany({
      body: { code: `FILL-${randomUserCode()}`, name: "远川科技" },
    })
    companyCount += 1
  }
  const code = `\u{10FFFF}${Date.now()}-${randomUserCode()}`
  await createCompany(page, code)
  const row = await companyRow(page, code)
  const previousPage = Number(
    await page.getByTestId("table-page-current").textContent(),
  )
  expect(previousPage).toBeGreaterThan(1)

  await row.getByTestId("company-actions").click()
  await page.getByTestId("delete-company").click()
  await page.getByTestId("confirm-delete-company").click()
  await expect(page.getByTestId("company-deleted-toast")).toBeVisible()
  await expect(page.getByTestId("table-total-count")).toHaveText(
    String(companyCount),
  )

  await expect(page.getByTestId("table-page-current")).toHaveText(
    String(previousPage - 1),
  )
  await expect(page.getByRole("row")).toHaveCount(51)
  await expect(page.getByText(zhCN.common.noResults)).toHaveCount(0)
  await expect(await companyRow(page, code)).toHaveCount(0)
})

test("Company detail reflects successful maintenance before and after refresh", async ({
  page,
}) => {
  const code = randomUserCode()
  await page.goto("/administrative")
  await createCompany(page, code)
  const row = await companyRow(page, code)

  await row.getByTestId("company-code-cell").click()
  const detail = page.getByTestId("company-detail")
  await expect(detail).toBeVisible()
  await expect(detail.getByTestId("company-detail-name")).toHaveText("远川科技")
  await expect(detail.getByTestId("company-detail-version")).toHaveText("1")

  await detail.getByTestId("company-actions").click()
  await page.getByTestId("edit-company").click()
  await page.getByTestId("edit-company-name-input").fill("星澜制造")
  await page.getByTestId("save-edit-company").click()
  await expect(page.getByTestId("company-updated-toast")).toBeVisible()
  await expect(detail.getByTestId("company-detail-name")).toHaveText("星澜制造")
  await expect(detail.getByTestId("company-detail-code")).toHaveText(code)
  await expect(detail.getByTestId("company-detail-version")).toHaveText("2")
  await page.getByTestId("close-company-detail").click()
  await expect(row).toContainText("星澜制造")

  await page.reload()
  await showFiftyCompanies(page)
  const refreshedRow = await companyRow(page, code)
  await refreshedRow.getByTestId("company-code-cell").click()
  await expect(detail.getByTestId("company-detail-name")).toHaveText("星澜制造")
  await expect(detail.getByTestId("company-detail-version")).toHaveText("2")
})

test("A stale company edit shows a localized conflict and rereads current data", async ({
  page,
}) => {
  const code = randomUserCode()
  await page.goto("/administrative")
  await createCompany(page, code)
  await configureGeneratedApiClient(page)
  const company = (
    await AdministrativeService.readCompanyByCode({ query: { code } })
  ).data

  const row = await companyRow(page, code)
  await row.getByTestId("company-actions").click()
  await page.getByTestId("edit-company").click()
  await AdministrativeService.updateCompany({
    path: { company_id: company.id },
    body: { name: "星澜制造", version: company.version },
  })

  await page.getByTestId("save-edit-company").click()
  await expect(page.getByTestId("error-toast")).toContainText(
    zhCN.errors.ADMIN_ORG_COMPANY_VERSION_CONFLICT,
  )
  await page.getByTestId("cancel-edit-company").click()
  await expect(row).toContainText("星澜制造")
  await page.reload()
  await showFiftyCompanies(page)
  await expect(await companyRow(page, code)).toContainText("星澜制造")
})

const staleConflictScenarios = [
  {
    name: "code correction",
    action: "correct-company-code",
    confirm: "save-company-code",
    cancel: "cancel-correct-company-code",
    initiallyInactive: false,
  },
  {
    name: "deactivation",
    action: "deactivate-company",
    confirm: "confirm-deactivate-company",
    cancel: "cancel-deactivate-company",
    initiallyInactive: false,
  },
  {
    name: "reactivation",
    action: "reactivate-company",
    confirm: "confirm-reactivate-company",
    cancel: "cancel-reactivate-company",
    initiallyInactive: true,
  },
  {
    name: "deletion",
    action: "delete-company",
    confirm: "confirm-delete-company",
    cancel: "cancel-delete-company",
    initiallyInactive: false,
  },
]

for (const scenario of staleConflictScenarios) {
  test(`Stale company ${scenario.name} shows conflict and rereads current data`, async ({
    page,
  }) => {
    const code = randomUserCode()
    await page.goto("/administrative")
    await createCompany(page, code)
    await configureGeneratedApiClient(page)
    let company = (
      await AdministrativeService.readCompanyByCode({ query: { code } })
    ).data
    if (scenario.initiallyInactive) {
      company = (
        await AdministrativeService.deactivateCompany({
          path: { company_id: company.id },
          body: { version: company.version },
        })
      ).data
      await page.reload()
      await showFiftyCompanies(page)
    }

    const row = await companyRow(page, code)
    await row.getByTestId("company-actions").click()
    await page.getByTestId(scenario.action).click()
    if (scenario.action === "correct-company-code") {
      await page
        .getByTestId("company-code-correction-input")
        .fill(`STALE-${randomUserCode()}`)
    }
    await AdministrativeService.updateCompany({
      path: { company_id: company.id },
      body: { name: "星澜制造", version: company.version },
    })

    await page.getByTestId(scenario.confirm).click()
    await expect(page.getByTestId("error-toast")).toContainText(
      zhCN.errors.ADMIN_ORG_COMPANY_VERSION_CONFLICT,
    )
    await page.getByTestId(scenario.cancel).click()
    await expect(row).toContainText("星澜制造")
    await expect(row).toContainText(code)
    await expect(row).toContainText(
      scenario.initiallyInactive
        ? zhCN.administrative.inactive
        : zhCN.administrative.active,
    )

    await page.reload()
    await showFiftyCompanies(page)
    await expect(await companyRow(page, code)).toContainText("星澜制造")
    await expect(row).toContainText(code)
  })
}

test("Every company maintenance action is available in Chinese and English", async ({
  page,
}) => {
  const code = randomUserCode()
  await page.goto("/administrative")
  await createCompany(page, code)
  const row = await companyRow(page, code)

  await row.getByTestId("company-actions").click()
  await expect(page.getByTestId("edit-company")).toHaveText(
    zhCN.administrative.edit.title,
  )
  await expect(page.getByTestId("correct-company-code")).toHaveText(
    zhCN.administrative.correctCode.title,
  )
  await expect(page.getByTestId("deactivate-company")).toHaveText(
    zhCN.administrative.deactivate.title,
  )
  await expect(page.getByTestId("delete-company")).toHaveText(
    zhCN.administrative.delete.title,
  )
  await page.keyboard.press("Escape")
  await expect(page.getByTestId("edit-company")).toHaveCount(0)

  await page.getByTestId("language-button").click()
  await page.getByTestId("language-en").click()
  await row.getByTestId("company-actions").click()
  await expect(page.getByTestId("edit-company")).toHaveText(
    en.administrative.edit.title,
  )
  await expect(page.getByTestId("correct-company-code")).toHaveText(
    en.administrative.correctCode.title,
  )
  await expect(page.getByTestId("deactivate-company")).toHaveText(
    en.administrative.deactivate.title,
  )
  await expect(page.getByTestId("delete-company")).toHaveText(
    en.administrative.delete.title,
  )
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
  await expect(page.getByRole("dialog")).not.toBeVisible()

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
