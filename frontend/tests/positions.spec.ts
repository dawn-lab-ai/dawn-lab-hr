import { expect, type Page, test } from "@playwright/test"
import { AdministrativeService, PositionsService } from "../src/client"
import { client } from "../src/client/client.gen"
import en from "../src/locales/en.json" with { type: "json" }
import zhCN from "../src/locales/zh-CN.json" with { type: "json" }
import { randomUserCode } from "./utils/random.ts"

test.use({ locale: "zh-CN" })

const apiUrl = process.env.VITE_API_URL ?? "http://localhost:8000"

async function configureGeneratedApiClient(page: Page) {
  const token = await page.evaluate(() => localStorage.getItem("access_token"))
  expect(token).toBeTruthy()
  client.setConfig({ baseURL: apiUrl, auth: () => token ?? "" })
}

async function bootstrap(page: Page) {
  await page.goto("/positions")
  await expect(page.getByTestId("header-brand")).toBeVisible()
  await configureGeneratedApiClient(page)
}

async function createCompany(code: string, name = "远川科技") {
  return (await AdministrativeService.createCompany({ body: { code, name } }))
    .data
}

async function createPosition(
  company: { id: string },
  code: string,
  name = "产品负责人",
) {
  return (
    await PositionsService.createPosition({
      body: { company_id: company.id, code, name },
    })
  ).data
}

async function openCompany(
  page: Page,
  company: { id: string; code: string; name: string },
) {
  await page.goto(`/positions?company=${company.id}`)
  await expect(page.getByTestId("positions-ready")).toBeVisible()
  await expect(page.getByTestId("position-list-company")).toHaveText(
    `${company.code} · ${company.name}`,
  )
}

async function openPositionActions(page: Page, code: string) {
  await positionRow(page, code).getByTestId("position-actions").click()
}

async function selectCompany(
  page: Page,
  company: { id: string; code: string; name: string },
  route: "/positions" | "/administrative" = "/positions",
) {
  await page.getByTestId("company-selector").click()
  await page
    .getByRole("option", {
      name: `${company.code} · ${company.name}`,
      exact: true,
    })
    .click()
  await expect(page).toHaveURL(`${route}?company=${company.id}`)
  await expect(
    page.getByTestId(
      route === "/positions" ? "positions-ready" : "departments-ready",
    ),
  ).toBeVisible()
}

function positionRow(page: Page, code: string) {
  return page.locator(
    `[data-testid="position-row"][data-position-code="${code}"]`,
  )
}

async function expectErrorToast(page: Page, message: string) {
  await expect(
    page.getByTestId("error-toast").filter({ hasText: message }),
  ).toBeVisible()
}

test("Create a company-shared position through the route-owned filter and persist it", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`POS-CREATE-${randomUserCode()}`)
  await page.reload()
  await expect(page.getByTestId("no-company-selected")).toBeVisible()
  await selectCompany(page, company)

  const code = `POS-${randomUserCode()}`
  await page.getByTestId("add-position").click()
  await page.getByTestId("position-code-input").fill(code)
  await page.getByTestId("position-name-input").fill("产品负责人")
  await expect(page.getByTestId("position-department-input")).toHaveCount(0)
  await page.getByTestId("save-position").click()
  await expect(page.getByTestId("position-created-toast")).toBeVisible()
  await expect(positionRow(page, code)).toContainText("产品负责人")

  await page.reload()
  await expect(page.getByTestId("positions-ready")).toBeVisible()
  await expect(positionRow(page, code)).toContainText("产品负责人")
  const persisted = await PositionsService.readPositionByCode({
    query: { company_id: company.id, code },
  })
  expect(persisted.data.company_id).toBe(company.id)
  expect(persisted.data.name).toBe("产品负责人")
})

test("Position and administrative URLs stay isolated across navigation, history, and reset", async ({
  page,
}) => {
  await bootstrap(page)
  const administrativeCompany = await createCompany(
    `POS-ADMIN-${randomUserCode()}`,
    "星澜制造",
  )
  const firstCompany = await createCompany(`POS-URL-A-${randomUserCode()}`)
  const secondCompany = await createCompany(
    `POS-URL-B-${randomUserCode()}`,
    "星澜制造",
  )
  const firstCode = `POS-A-${randomUserCode()}`
  const secondCode = `POS-B-${randomUserCode()}`
  await PositionsService.createPosition({
    body: {
      company_id: firstCompany.id,
      code: firstCode,
      name: "远川产品负责人",
    },
  })
  await PositionsService.createPosition({
    body: {
      company_id: secondCompany.id,
      code: secondCode,
      name: "星澜产品负责人",
    },
  })
  await page.goto("/positions")

  await selectCompany(page, firstCompany)
  await expect(positionRow(page, firstCode)).toBeVisible()
  await expect(positionRow(page, secondCode)).toHaveCount(0)

  await page
    .getByRole("link", { name: zhCN.nav.administrative, exact: true })
    .click()
  await expect(page).toHaveURL("/administrative")
  await selectCompany(page, administrativeCompany, "/administrative")

  await page
    .getByRole("link", { name: zhCN.nav.positions, exact: true })
    .click()
  await expect(page).toHaveURL(`/positions?company=${firstCompany.id}`)
  await expect(positionRow(page, firstCode)).toBeVisible()

  await page
    .getByRole("link", { name: zhCN.nav.administrative, exact: true })
    .click()
  await expect(page).toHaveURL(
    `/administrative?company=${administrativeCompany.id}`,
  )

  await page
    .getByRole("link", { name: zhCN.nav.positions, exact: true })
    .click()
  await selectCompany(page, secondCompany)
  await expect(positionRow(page, secondCode)).toBeVisible()
  await expect(positionRow(page, firstCode)).toHaveCount(0)

  await page.reload()
  await expect(page).toHaveURL(`/positions?company=${secondCompany.id}`)
  await expect(positionRow(page, secondCode)).toBeVisible()
  await page.goBack()
  await expect(page).toHaveURL(`/positions?company=${firstCompany.id}`)
  await expect(positionRow(page, firstCode)).toBeVisible()
  await page.goForward()
  await expect(page).toHaveURL(`/positions?company=${secondCompany.id}`)
  await expect(positionRow(page, secondCode)).toBeVisible()

  await page.getByTestId("reset-company-filter").click()
  await expect(page).toHaveURL("/positions")
  await expect(page.getByTestId("no-company-selected")).toBeVisible()
  await page
    .getByRole("link", { name: zhCN.nav.administrative, exact: true })
    .click()
  await expect(page).toHaveURL(
    `/administrative?company=${administrativeCompany.id}`,
  )
  await page
    .getByRole("link", { name: zhCN.nav.positions, exact: true })
    .click()
  await expect(page).toHaveURL("/positions")
  await expect(page.getByTestId("no-company-selected")).toBeVisible()

  await page.goto("/positions?company=not-a-uuid")
  await expect(page.getByTestId("no-company-selected")).toBeVisible()
  await expect(page.getByTestId("reset-company-filter")).toHaveCount(0)
})

test("Ordinary edit and code correction stay separate, cancellable, and persistent", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`POS-EDIT-${randomUserCode()}`)
  const originalCode = `POS-OLD-${randomUserCode()}`
  const correctedCode = `POS-NEW-${randomUserCode()}`
  const original = await createPosition(company, originalCode, "原职位名称")
  await openCompany(page, company)

  await openPositionActions(page, originalCode)
  await page.getByTestId("edit-position").click()
  await page.getByTestId("edit-position-name-input").fill("取消的名称")
  await expect(page.getByRole("dialog")).not.toContainText("默认部门")
  await expect(page.getByRole("dialog")).not.toContainText("适用部门")
  await page.getByTestId("cancel-edit-position").click()
  await expect(positionRow(page, originalCode)).toContainText("原职位名称")
  await expect(positionRow(page, originalCode)).not.toContainText("取消的名称")

  await openPositionActions(page, originalCode)
  await page.getByTestId("edit-position").click()
  await page.getByTestId("edit-position-name-input").fill("高级产品负责人")
  await page.getByTestId("save-edit-position").click()
  await expect(page.getByTestId("position-updated-toast")).toBeVisible()
  await expect(positionRow(page, originalCode)).toContainText("高级产品负责人")

  await openPositionActions(page, originalCode)
  await page.getByTestId("correct-position-code").click()
  await page.getByTestId("position-code-correction-input").fill(correctedCode)
  await page.getByTestId("cancel-correct-position-code").click()
  await expect(positionRow(page, originalCode)).toBeVisible()

  await openPositionActions(page, originalCode)
  await page.getByTestId("correct-position-code").click()
  await page.getByTestId("position-code-correction-input").fill(correctedCode)
  await page.getByTestId("save-position-code").click()
  await expect(page.getByTestId("position-code-corrected-toast")).toBeVisible()
  await expect(positionRow(page, originalCode)).toHaveCount(0)
  await expect(positionRow(page, correctedCode)).toContainText("高级产品负责人")

  await page.reload()
  await expect(page.getByTestId("positions-ready")).toBeVisible()
  await expect(positionRow(page, correctedCode)).toContainText("高级产品负责人")
  const persisted = await PositionsService.readPositionByCode({
    query: { company_id: company.id, code: correctedCode },
  })
  expect(persisted.data.id).toBe(original.id)
  expect(persisted.data.company_id).toBe(company.id)
})

test("Position status changes and deletion require confirmation and persist", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`POS-STATUS-${randomUserCode()}`)
  const code = `POS-LIFECYCLE-${randomUserCode()}`
  await createPosition(company, code)
  await openCompany(page, company)

  await openPositionActions(page, code)
  await page.getByTestId("deactivate-position").click()
  await page.getByTestId("cancel-deactivate-position").click()
  await expect(positionRow(page, code)).toContainText(
    zhCN.administrative.active,
  )

  await openPositionActions(page, code)
  await page.getByTestId("deactivate-position").click()
  await page.getByTestId("confirm-deactivate-position").click()
  await expect(page.getByTestId("position-deactivated-toast")).toBeVisible()
  await expect(positionRow(page, code)).toContainText(
    zhCN.administrative.inactive,
  )
  await page.reload()
  await expect(page.getByTestId("positions-ready")).toBeVisible()
  await expect(positionRow(page, code)).toContainText(
    zhCN.administrative.inactive,
  )

  await openPositionActions(page, code)
  await page.getByTestId("reactivate-position").click()
  await page.getByTestId("cancel-reactivate-position").click()
  await expect(positionRow(page, code)).toContainText(
    zhCN.administrative.inactive,
  )
  await openPositionActions(page, code)
  await page.getByTestId("reactivate-position").click()
  await page.getByTestId("confirm-reactivate-position").click()
  await expect(page.getByTestId("position-reactivated-toast")).toBeVisible()
  await expect(positionRow(page, code)).toContainText(
    zhCN.administrative.active,
  )

  await openPositionActions(page, code)
  await page.getByTestId("delete-position").click()
  await page.getByTestId("cancel-delete-position").click()
  await expect(positionRow(page, code)).toBeVisible()
  await openPositionActions(page, code)
  await page.getByTestId("delete-position").click()
  await page.getByTestId("confirm-delete-position").click()
  await expect(page.getByTestId("position-deleted-toast")).toBeVisible()
  await expect(positionRow(page, code)).toHaveCount(0)
  await page.reload()
  await expect(page.getByTestId("positions-ready")).toBeVisible()
  await expect(positionRow(page, code)).toHaveCount(0)
})

test("Real conflicts, cancellation, and every position action are localized", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`POS-ERROR-${randomUserCode()}`)
  const code = `POS-CONFLICT-${randomUserCode()}`
  const position = await createPosition(company, code, "原职位名称")
  await openCompany(page, company)

  const cancelledCode = `POS-CANCEL-${randomUserCode()}`
  await page.getByTestId("add-position").click()
  await page.getByTestId("position-code-input").fill(cancelledCode)
  await page.getByTestId("position-name-input").fill("不保存的职位")
  await expect(page.getByRole("dialog")).not.toContainText("部门")
  await page.getByTestId("cancel-create-position").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await expect(positionRow(page, cancelledCode)).toHaveCount(0)

  await page.getByTestId("add-position").click()
  await page.getByTestId("position-code-input").fill(code.toUpperCase())
  await page.getByTestId("position-name-input").fill("重复编码")
  await page.getByTestId("save-position").click()
  await expectErrorToast(page, zhCN.errors.POSITION_CODE_CONFLICT)
  await page.getByTestId("cancel-create-position").click()

  await openPositionActions(page, code)
  await page.getByTestId("edit-position").click()
  await page.getByTestId("edit-position-name-input").fill("页面修改")
  await PositionsService.updatePosition({
    path: { position_id: position.id },
    body: { name: "并发修改", version: position.version },
  })
  await page.getByTestId("save-edit-position").click()
  await expectErrorToast(page, zhCN.errors.POSITION_VERSION_CONFLICT)
  await page.getByTestId("cancel-edit-position").click()
  await expect(positionRow(page, code)).toContainText("并发修改")

  await page.getByTestId("language-button").click()
  await page.getByTestId("language-en").click()
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    en.positions.title,
  )
  await openPositionActions(page, code)
  await expect(page.getByTestId("edit-position")).toHaveText(
    en.positions.edit.title,
  )
  await expect(page.getByTestId("correct-position-code")).toHaveText(
    en.positions.correctCode.title,
  )
  await expect(page.getByTestId("deactivate-position")).toHaveText(
    en.positions.deactivate.title,
  )
  await expect(page.getByTestId("delete-position")).toHaveText(
    en.positions.delete.title,
  )
  await page.keyboard.press("Escape")

  await page.getByTestId("add-position").click()
  await expect(page.getByRole("dialog")).not.toContainText(/department/i)
  await page.getByTestId("position-code-input").fill(code)
  await page.getByTestId("position-name-input").fill("Duplicate code")
  await page.getByTestId("save-position").click()
  await expectErrorToast(page, en.errors.POSITION_CODE_CONFLICT)
  await page.getByTestId("cancel-create-position").click()

  const errorCodes = [
    "POSITION_NOT_FOUND",
    "POSITION_CODE_CONFLICT",
    "POSITION_VERSION_CONFLICT",
    "POSITION_DELETE_PROTECTED",
  ] as const
  for (const errorCode of errorCodes) {
    expect(zhCN.errors[errorCode]).toBeTruthy()
    expect(en.errors[errorCode]).toBeTruthy()
    expect(zhCN.errors[errorCode]).not.toBe(en.errors[errorCode])
  }
})
