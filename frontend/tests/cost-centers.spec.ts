import { expect, type Page, test } from "@playwright/test"
import {
  AdministrativeService,
  type CompanyPublic,
  CostCentersService,
  EmployeesService,
  PositionsService,
} from "../src/client"
import { client } from "../src/client/client.gen"
import en from "../src/locales/en.json" with { type: "json" }
import zhCN from "../src/locales/zh-CN.json" with { type: "json" }
import { selectOption } from "./utils/employees.ts"
import { randomUserCode } from "./utils/random.ts"

test.use({ locale: "zh-CN" })

const apiUrl = process.env.VITE_API_URL ?? "http://localhost:8000"

async function configureGeneratedApiClient(page: Page) {
  const token = await page.evaluate(() => localStorage.getItem("access_token"))
  expect(token).toBeTruthy()
  client.setConfig({ baseURL: apiUrl, auth: () => token ?? "" })
}

async function bootstrap(page: Page) {
  await page.goto("/cost-centers")
  await expect(page.getByTestId("header-brand")).toBeVisible()
  await configureGeneratedApiClient(page)
}

async function createCompany(code: string, name = "远川科技") {
  return (await AdministrativeService.createCompany({ body: { code, name } }))
    .data
}

async function createCostCenter(
  company: CompanyPublic,
  code: string,
  name = "远川研发",
  parentId: string | null = null,
  sortOrder = 0,
) {
  return (
    await CostCentersService.createCostCenter({
      body: {
        company_id: company.id,
        code,
        name,
        parent_id: parentId,
        sort_order: sortOrder,
      },
    })
  ).data
}

async function expectErrorToast(page: Page, message: string) {
  await expect(
    page.getByTestId("error-toast").filter({ hasText: message }),
  ).toBeVisible()
}

function costCenterItem(page: Page, code: string) {
  return page.locator(
    `[data-testid="cost-center-item"][data-cost-center-code="${code}"]`,
  )
}

function costCenterNode(page: Page, code: string) {
  return page.locator(
    `[data-testid="cost-center-node"][data-cost-center-code="${code}"]`,
  )
}

async function openCompany(page: Page, company: CompanyPublic) {
  await page.goto(`/cost-centers?company=${company.id}`)
  await expect(page.getByTestId("cost-centers-ready")).toBeVisible()
  await expect(page.getByTestId("cost-center-tree-company")).toHaveText(
    `${company.code} · ${company.name}`,
  )
  await expect(page.getByTestId("company-selector")).toContainText(company.code)
}

async function openCostCenterActions(page: Page, code: string) {
  await costCenterNode(page, code).getByTestId("cost-center-actions").click()
}

async function selectCompany(page: Page, company: CompanyPublic) {
  await page.getByTestId("company-selector").click()
  await page
    .getByRole("option", {
      name: `${company.code} · ${company.name}`,
      exact: true,
    })
    .click()
  await expect(page).toHaveURL(`/cost-centers?company=${company.id}`)
  await expect(page.getByTestId("cost-centers-ready")).toBeVisible()
}

async function createCostCenterThroughUi({
  page,
  parentCode,
  code,
  name,
  note = "",
  sortOrder = "0",
}: {
  page: Page
  parentCode?: string
  code: string
  name: string
  note?: string
  sortOrder?: string
}) {
  if (parentCode) {
    await costCenterNode(page, parentCode)
      .getByTestId("add-child-cost-center")
      .click()
  } else {
    await page.getByTestId("add-root-cost-center").click()
  }
  await page.getByTestId("cost-center-code-input").fill(code)
  await page.getByTestId("cost-center-name-input").fill(name)
  await page.getByTestId("cost-center-note-input").fill(note)
  await page.getByTestId("cost-center-sort-order-input").fill(sortOrder)
  await page.getByTestId("save-cost-center").click()
  await expect(
    page.getByTestId("cost-center-created-toast").last(),
  ).toBeVisible()
  await expect(page.getByRole("dialog")).toHaveCount(0)
}

test("The route owns a validated company URL filter with refresh, history, and reset", async ({
  page,
}) => {
  await bootstrap(page)
  const firstCode = `URL-A-${randomUserCode()}`
  const secondCode = `URL-B-${randomUserCode()}`
  const first = await createCompany(firstCode, "远川科技")
  const second = await createCompany(secondCode, "星澜制造")
  const firstRoot = await createCostCenter(first, `A-ROOT-${randomUserCode()}`)
  const secondRoot = await createCostCenter(
    second,
    `B-ROOT-${randomUserCode()}`,
  )
  await page.goto("/cost-centers")

  await expect(page.getByTestId("no-company-selected")).toBeVisible()
  await expect(page.getByTestId("cost-center-section")).toHaveCount(0)
  await selectCompany(page, first)
  await expect(costCenterNode(page, firstRoot.code)).toBeVisible()
  await expect(costCenterNode(page, secondRoot.code)).toHaveCount(0)
  await expect(page.getByTestId("header-company-status")).toHaveText(
    zhCN.administrative.active,
  )

  await page.reload()
  await expect(page).toHaveURL(`/cost-centers?company=${first.id}`)
  await expect(costCenterNode(page, firstRoot.code)).toBeVisible()
  await selectCompany(page, second)
  await expect(costCenterNode(page, secondRoot.code)).toBeVisible()

  await page.goBack()
  await expect(page).toHaveURL(`/cost-centers?company=${first.id}`)
  await expect(costCenterNode(page, firstRoot.code)).toBeVisible()
  await page.goForward()
  await expect(page).toHaveURL(`/cost-centers?company=${second.id}`)
  await expect(costCenterNode(page, secondRoot.code)).toBeVisible()

  await page.getByTestId("reset-company-filter").click()
  await expect(page).toHaveURL("/cost-centers")
  await expect(page.getByTestId("no-company-selected")).toBeVisible()
  await expect(page.getByTestId("reset-company-filter")).toHaveCount(0)
  await page.goBack()
  await expect(page).toHaveURL(`/cost-centers?company=${second.id}`)
  await expect(costCenterNode(page, secondRoot.code)).toBeVisible()

  await page.goto("/cost-centers?company=not-a-uuid")
  await expect(page.getByTestId("no-company-selected")).toBeVisible()
  await expect(page.getByTestId("cost-center-section")).toHaveCount(0)
  await expect(page.getByTestId("reset-company-filter")).toHaveCount(0)
})

test("Cost-center, administrative, and position routes restore independent company URLs", async ({
  page,
}) => {
  await bootstrap(page)
  const first = await createCompany(`INDEPENDENT-A-${randomUserCode()}`)
  const second = await createCompany(`INDEPENDENT-B-${randomUserCode()}`)
  const third = await createCompany(`INDEPENDENT-C-${randomUserCode()}`)
  await createCostCenter(first, `INDEPENDENT-ROOT-${randomUserCode()}`)

  await page.goto(`/cost-centers?company=${first.id}`)
  await expect(page.getByTestId("cost-centers-ready")).toBeVisible()

  await page
    .getByRole("link", { name: zhCN.nav.administrative, exact: true })
    .click()
  await page.getByTestId("company-selector").click()
  await page
    .getByRole("option", {
      name: `${second.code} · ${second.name}`,
      exact: true,
    })
    .click()
  await expect(page).toHaveURL(`/administrative?company=${second.id}`)
  await expect(page.getByTestId("departments-ready")).toBeVisible()

  await page
    .getByRole("link", { name: zhCN.nav.positions, exact: true })
    .click()
  await page.getByTestId("company-selector").click()
  await page
    .getByRole("option", {
      name: `${third.code} · ${third.name}`,
      exact: true,
    })
    .click()
  await expect(page).toHaveURL(`/positions?company=${third.id}`)
  await expect(page.getByTestId("positions-ready")).toBeVisible()

  await page
    .getByRole("link", { name: zhCN.nav.costCenters, exact: true })
    .click()
  await expect(page).toHaveURL(`/cost-centers?company=${first.id}`)
  await expect(page.getByTestId("cost-centers-ready")).toBeVisible()

  await page
    .getByRole("link", { name: zhCN.nav.administrative, exact: true })
    .click()
  await expect(page).toHaveURL(`/administrative?company=${second.id}`)
  await expect(page.getByTestId("departments-ready")).toBeVisible()

  await page
    .getByRole("link", { name: zhCN.nav.positions, exact: true })
    .click()
  await expect(page).toHaveURL(`/positions?company=${third.id}`)
  await expect(page.getByTestId("positions-ready")).toBeVisible()
})

test("Root and arbitrary child creation, sorting, cancellation, and refresh persist", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`TREE-${randomUserCode()}`)
  await openCompany(page, company)
  await expect(page.getByTestId("cost-center-item")).toHaveCount(0)

  const cancelledCode = `CANCEL-${randomUserCode()}`
  await page.getByTestId("add-root-cost-center").click()
  await page.getByTestId("cost-center-code-input").fill(cancelledCode)
  await page.getByTestId("cost-center-name-input").fill("不保存的成本中心")
  await page.getByTestId("cancel-create-cost-center").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await expect(costCenterNode(page, cancelledCode)).toHaveCount(0)

  const laterRootCode = `ROOT-20-${randomUserCode()}`
  const earlierRootCode = `ROOT-10-${randomUserCode()}`
  await createCostCenterThroughUi({
    page,
    code: laterRootCode,
    name: "后排序根成本中心",
    sortOrder: "20",
  })
  await createCostCenterThroughUi({
    page,
    code: earlierRootCode,
    name: "先排序根成本中心",
    sortOrder: "10",
  })
  const roots = page.locator(
    '[data-testid="cost-center-tree"] > [data-testid="cost-center-item"]',
  )
  await expect(roots.nth(0)).toHaveAttribute(
    "data-cost-center-code",
    earlierRootCode,
  )
  await expect(roots.nth(1)).toHaveAttribute(
    "data-cost-center-code",
    laterRootCode,
  )
  const laterRoot = await readCostCenter(company.id, laterRootCode)

  const childCode = `CHILD-${randomUserCode()}`
  await createCostCenterThroughUi({
    page,
    parentCode: laterRootCode,
    code: childCode,
    name: "一级下级",
    sortOrder: "-1",
  })
  await expect(costCenterItem(page, childCode)).toHaveAttribute(
    "data-parent-id",
    laterRoot.id,
  )
  const child = await readCostCenter(company.id, childCode)
  const grandchildCode = `GRAND-${randomUserCode()}`
  await createCostCenterThroughUi({
    page,
    parentCode: childCode,
    code: grandchildCode,
    name: "二级下级",
    note: "车间直接成本",
  })
  await expect(costCenterItem(page, grandchildCode)).toHaveAttribute(
    "data-parent-id",
    child.id,
  )
  await expect(
    costCenterNode(page, grandchildCode).getByTestId("cost-center-path"),
  ).toHaveText(
    `${laterRoot.code} · ${laterRoot.name} / ${child.code} · ${child.name} / ${grandchildCode} · 二级下级`,
  )
  await expect(
    costCenterNode(page, grandchildCode).getByTestId("cost-center-note"),
  ).toHaveText("车间直接成本")

  await page.reload()
  await expect(page.getByTestId("cost-centers-ready")).toBeVisible()
  await expect(costCenterNode(page, earlierRootCode)).toBeVisible()
  await expect(costCenterItem(page, childCode)).toHaveAttribute(
    "data-parent-id",
    laterRoot.id,
  )
  await expect(costCenterItem(page, grandchildCode)).toHaveAttribute(
    "data-parent-id",
    child.id,
  )
})

test("Ordinary edit and code correction stay separate, cancellable, and persistent", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`EDIT-${randomUserCode()}`)
  const originalCode = `DEPT-${randomUserCode()}`
  const correctedCode = `FIXED-${randomUserCode()}`
  await createCostCenter(company, originalCode, "原成本中心名称", null, 2)
  await openCompany(page, company)

  await openCostCenterActions(page, originalCode)
  await page.getByTestId("edit-cost-center").click()
  await page.getByTestId("edit-cost-center-name-input").fill("取消的名称")
  await page.getByTestId("edit-cost-center-note-input").fill("取消的备注")
  await page.getByTestId("edit-cost-center-sort-order-input").fill("99")
  await page.getByTestId("cancel-edit-cost-center").click()
  await expect(costCenterNode(page, originalCode)).toContainText(
    "原成本中心名称",
  )
  await expect(costCenterNode(page, originalCode)).not.toContainText(
    "取消的名称",
  )

  await openCostCenterActions(page, originalCode)
  await page.getByTestId("edit-cost-center").click()
  await page.getByTestId("edit-cost-center-name-input").fill("星澜研发")
  await page.getByTestId("edit-cost-center-note-input").fill("更新后的成本备注")
  await page.getByTestId("edit-cost-center-sort-order-input").fill("7")
  await page.getByTestId("save-edit-cost-center").click()
  await expect(page.getByTestId("cost-center-updated-toast")).toBeVisible()
  await expect(costCenterNode(page, originalCode)).toContainText("星澜研发")
  await expect(
    costCenterNode(page, originalCode).getByTestId("cost-center-note"),
  ).toHaveText("更新后的成本备注")
  await expect(costCenterNode(page, originalCode)).toContainText(
    zhCN.costCenters.tree.sortOrder.replace("{{order}}", "7"),
  )

  await openCostCenterActions(page, originalCode)
  await page.getByTestId("correct-cost-center-code").click()
  await page
    .getByTestId("cost-center-code-correction-input")
    .fill(correctedCode)
  await page.getByTestId("cancel-correct-cost-center-code").click()
  await expect(costCenterNode(page, originalCode)).toBeVisible()

  await openCostCenterActions(page, originalCode)
  await page.getByTestId("correct-cost-center-code").click()
  await page
    .getByTestId("cost-center-code-correction-input")
    .fill(correctedCode)
  await page.getByTestId("save-cost-center-code").click()
  await expect(
    page.getByTestId("cost-center-code-corrected-toast"),
  ).toBeVisible()
  await expect(costCenterNode(page, originalCode)).toHaveCount(0)
  await expect(costCenterNode(page, correctedCode)).toContainText("星澜研发")

  await page.reload()
  await expect(page.getByTestId("cost-centers-ready")).toBeVisible()
  await expect(costCenterNode(page, correctedCode)).toContainText("星澜研发")
  await expect(costCenterNode(page, correctedCode)).toContainText(
    "更新后的成本备注",
  )
  await expect(costCenterNode(page, correctedCode)).toContainText("7")
})

test("Parent moves exclude self and descendants, protect inactive parents, and preserve the subtree", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`MOVE-${randomUserCode()}`)
  const rootA = await createCostCenter(
    company,
    `MOVE-A-${randomUserCode()}`,
    "原上级",
  )
  const rootB = await createCostCenter(
    company,
    `MOVE-B-${randomUserCode()}`,
    "新上级",
  )
  const nestedTarget = await createCostCenter(
    company,
    `MOVE-TARGET-${randomUserCode()}`,
    "嵌套候选上级",
    rootB.id,
  )
  const child = await createCostCenter(
    company,
    `MOVE-CHILD-${randomUserCode()}`,
    "移动成本中心",
    rootA.id,
  )
  const grandchild = await createCostCenter(
    company,
    `MOVE-GRAND-${randomUserCode()}`,
    "随动下级",
    child.id,
  )
  const inactive = await createCostCenter(
    company,
    `MOVE-INACTIVE-${randomUserCode()}`,
    "停用候选",
  )
  await CostCentersService.deactivateCostCenter({
    path: { cost_center_id: inactive.id },
    body: { version: inactive.version },
  })
  await openCompany(page, company)

  await openCostCenterActions(page, child.code)
  await page.getByTestId("move-cost-center").click()
  await page.getByTestId("move-cost-center-parent").click()
  await expect(
    page.locator(
      `[data-testid="move-parent-option"][data-cost-center-id="${child.id}"]`,
    ),
  ).toHaveCount(0)
  await expect(
    page.locator(
      `[data-testid="move-parent-option"][data-cost-center-id="${grandchild.id}"]`,
    ),
  ).toHaveCount(0)
  await expect(
    page.locator(
      `[data-testid="move-parent-option"][data-cost-center-id="${rootA.id}"]`,
    ),
  ).toBeEnabled()
  await expect(
    page.locator(
      `[data-testid="move-parent-option"][data-cost-center-id="${inactive.id}"]`,
    ),
  ).toBeDisabled()
  await expect(
    page.locator(
      `[data-testid="move-parent-option"][data-cost-center-id="${nestedTarget.id}"]`,
    ),
  ).toContainText(
    `${rootB.code} · ${rootB.name} / ${nestedTarget.code} · ${nestedTarget.name}`,
  )
  await page
    .locator(
      `[data-testid="move-parent-option"][data-cost-center-id="${rootA.id}"]`,
    )
    .click()
  await page.getByTestId("cancel-move-cost-center").click()
  await expect(costCenterItem(page, child.code)).toHaveAttribute(
    "data-parent-id",
    rootA.id,
  )

  await openCostCenterActions(page, child.code)
  await page.getByTestId("move-cost-center").click()
  await page.getByTestId("move-cost-center-parent").click()
  await page
    .locator(
      `[data-testid="move-parent-option"][data-cost-center-id="${rootB.id}"]`,
    )
    .click()
  await page.getByTestId("confirm-move-cost-center").click()
  await expect(page.getByTestId("cost-center-moved-toast")).toBeVisible()
  await expect(costCenterItem(page, child.code)).toHaveAttribute(
    "data-parent-id",
    rootB.id,
  )
  await expect(costCenterItem(page, grandchild.code)).toHaveAttribute(
    "data-parent-id",
    child.id,
  )

  await CostCentersService.deactivateCostCenter({
    path: { cost_center_id: rootB.id },
    body: { version: rootB.version },
  })
  await page.reload()
  await expect(page.getByTestId("cost-centers-ready")).toBeVisible()
  await openCostCenterActions(page, child.code)
  await page.getByTestId("move-cost-center").click()
  await page.getByTestId("move-cost-center-parent").click()
  await expect(
    page.locator(
      `[data-testid="move-parent-option"][data-cost-center-id="${rootB.id}"]`,
    ),
  ).toBeEnabled()
  await page
    .locator(
      `[data-testid="move-parent-option"][data-cost-center-id="${rootB.id}"]`,
    )
    .click()
  await page.getByTestId("cancel-move-cost-center").click()

  await openCostCenterActions(page, child.code)
  await page.getByTestId("move-cost-center").click()
  await page.getByTestId("move-cost-center-parent").click()
  await page.getByTestId("move-cost-center-root").click()
  await page.getByTestId("confirm-move-cost-center").click()
  await expect(page.getByTestId("cost-center-moved-toast").last()).toBeVisible()
  await expect(costCenterItem(page, child.code)).not.toHaveAttribute(
    "data-parent-id",
    /.+/,
  )
  await page.reload()
  await expect(page.getByTestId("cost-centers-ready")).toBeVisible()
  await expect(costCenterItem(page, grandchild.code)).toHaveAttribute(
    "data-parent-id",
    child.id,
  )
})

test("CostCenter status changes and leaf deletion require confirmation and persist", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`STATUS-${randomUserCode()}`)
  const root = await createCostCenter(
    company,
    `STATUS-ROOT-${randomUserCode()}`,
  )
  const leaf = await createCostCenter(
    company,
    `STATUS-LEAF-${randomUserCode()}`,
    "叶成本中心",
    root.id,
  )
  await openCompany(page, company)

  await openCostCenterActions(page, root.code)
  await expect(page.getByTestId("delete-cost-center")).toBeDisabled()
  await page.keyboard.press("Escape")
  await expect(page.getByTestId("delete-cost-center")).toHaveCount(0)

  await openCostCenterActions(page, leaf.code)
  await page.getByTestId("deactivate-cost-center").click()
  await page.getByTestId("cancel-deactivate-cost-center").click()
  await expect(costCenterNode(page, leaf.code)).toContainText(
    zhCN.administrative.active,
  )
  await openCostCenterActions(page, leaf.code)
  await page.getByTestId("deactivate-cost-center").click()
  await page.getByTestId("confirm-deactivate-cost-center").click()
  await expect(page.getByTestId("cost-center-deactivated-toast")).toBeVisible()
  await expect(costCenterNode(page, leaf.code)).toContainText(
    zhCN.administrative.inactive,
  )
  await page.reload()
  await expect(page.getByTestId("cost-centers-ready")).toBeVisible()
  await expect(costCenterNode(page, leaf.code)).toContainText(
    zhCN.administrative.inactive,
  )

  await openCostCenterActions(page, leaf.code)
  await page.getByTestId("reactivate-cost-center").click()
  await page.getByTestId("cancel-reactivate-cost-center").click()
  await expect(costCenterNode(page, leaf.code)).toContainText(
    zhCN.administrative.inactive,
  )
  await openCostCenterActions(page, leaf.code)
  await page.getByTestId("reactivate-cost-center").click()
  await page.getByTestId("confirm-reactivate-cost-center").click()
  await expect(page.getByTestId("cost-center-reactivated-toast")).toBeVisible()
  await expect(costCenterNode(page, leaf.code)).toContainText(
    zhCN.administrative.active,
  )

  await openCostCenterActions(page, leaf.code)
  await page.getByTestId("delete-cost-center").click()
  await page.getByTestId("cancel-delete-cost-center").click()
  await expect(costCenterNode(page, leaf.code)).toBeVisible()
  await openCostCenterActions(page, leaf.code)
  await page.getByTestId("delete-cost-center").click()
  await page.getByTestId("confirm-delete-cost-center").click()
  await expect(page.getByTestId("cost-center-deleted-toast")).toBeVisible()
  await expect(costCenterNode(page, leaf.code)).toHaveCount(0)
  await page.reload()
  await expect(page.getByTestId("cost-centers-ready")).toBeVisible()
  await expect(costCenterNode(page, leaf.code)).toHaveCount(0)
  await expect(costCenterNode(page, root.code)).toBeVisible()
})

test("Real backend conflicts show localized errors and invalidate the current tree", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`ERROR-${randomUserCode()}`)
  const root = await createCostCenter(
    company,
    `ERROR-ROOT-${randomUserCode()}`,
    "原成本中心名称",
  )
  await openCompany(page, company)

  await page.getByTestId("add-root-cost-center").click()
  await page.getByTestId("cost-center-code-input").fill(root.code.toUpperCase())
  await page.getByTestId("cost-center-name-input").fill("重复编码")
  await page.getByTestId("save-cost-center").click()
  await expectErrorToast(page, zhCN.errors.COST_CENTER_CODE_CONFLICT)
  await page.getByTestId("cancel-create-cost-center").click()

  await openCostCenterActions(page, root.code)
  await page.getByTestId("edit-cost-center").click()
  await page.getByTestId("edit-cost-center-name-input").fill("页面修改")
  await CostCentersService.updateCostCenter({
    path: { cost_center_id: root.id },
    body: {
      name: "并发修改",
      note: null,
      sort_order: 3,
      version: root.version,
    },
  })
  await page.getByTestId("save-edit-cost-center").click()
  await expectErrorToast(page, zhCN.errors.COST_CENTER_VERSION_CONFLICT)
  await page.getByTestId("cancel-edit-cost-center").click()
  await expect(costCenterNode(page, root.code)).toContainText("并发修改")

  await openCostCenterActions(page, root.code)
  await page.getByTestId("delete-cost-center").click()
  const child = await createCostCenter(
    company,
    `ERROR-CHILD-${randomUserCode()}`,
    "并发新增下级",
    root.id,
  )
  await page.getByTestId("confirm-delete-cost-center").click()
  await expectErrorToast(page, zhCN.errors.COST_CENTER_DELETE_PROTECTED)
  await page.getByTestId("cancel-delete-cost-center").click()
  await expect(costCenterNode(page, root.code)).toBeVisible()
  await expect(costCenterNode(page, child.code)).toBeVisible()

  const blockedCode = `ERROR-BLOCKED-${randomUserCode()}`
  await costCenterNode(page, child.code)
    .getByTestId("add-child-cost-center")
    .click()
  await page.getByTestId("cost-center-code-input").fill(blockedCode)
  await page.getByTestId("cost-center-name-input").fill("停用父级的新下级")
  await CostCentersService.deactivateCostCenter({
    path: { cost_center_id: child.id },
    body: { version: child.version },
  })
  await page.getByTestId("save-cost-center").click()
  await expectErrorToast(page, zhCN.errors.COST_CENTER_PARENT_INACTIVE)
  await page.getByTestId("cancel-create-cost-center").click()
  await expect(costCenterNode(page, blockedCode)).toHaveCount(0)
  await expect(
    costCenterNode(page, child.code).getByTestId("add-child-cost-center"),
  ).toBeDisabled()
})

test("Migrate-and-delete moves every working reference, then deletes and persists", async ({
  page,
}) => {
  await bootstrap(page)
  const homeCompany = await createCompany(`MDEL-HOME-${randomUserCode()}`)
  const department = (
    await AdministrativeService.createDepartment({
      body: {
        company_id: homeCompany.id,
        code: `MDEL-D-${randomUserCode()}`,
        name: "People Operations",
        parent_id: null,
        sort_order: 0,
      },
    })
  ).data
  const position = (
    await PositionsService.createPosition({
      body: {
        company_id: homeCompany.id,
        code: `MDEL-P-${randomUserCode()}`,
        name: "HR Specialist",
      },
    })
  ).data
  const source = await createCostCenter(
    homeCompany,
    `MDEL-SRC-${randomUserCode()}`,
  )
  const foreignCompany = await createCompany(
    `MDEL-FOREIGN-${randomUserCode()}`,
    "远川贸易",
  )
  const target = await createCostCenter(
    foreignCompany,
    `MDEL-DST-${randomUserCode()}`,
    "远川制造成本",
  )
  const onboard = async (code: string, costCenterId: string | null) =>
    (
      await EmployeesService.onboardEmployee({
        body: {
          code,
          name: "林岚",
          gender: null,
          status: "probation",
          hire_date: "2026-01-01",
          company_id: homeCompany.id,
          department_id: department.id,
          position_id: position.id,
          supervisor_id: null,
          cost_center_id: costCenterId,
        },
      })
    ).data
  const working = await onboard(`MDEL-WORK-${randomUserCode()}`, source.id)
  const leaving = await onboard(`MDEL-GONE-${randomUserCode()}`, source.id)
  await EmployeesService.terminateEmployee({
    path: { employee_id: leaving.id },
    body: {
      termination_date: new Date().toISOString().slice(0, 10),
      version: leaving.version,
    },
  })

  await openCompany(page, homeCompany)

  await openCostCenterActions(page, source.code)
  await page.getByTestId("delete-cost-center").click()
  await page.getByTestId("cost-center-delete-mode").click()
  await page
    .getByRole("option", { name: zhCN.costCenters.delete.modeMigrate })
    .click()
  await selectOption(
    page,
    "migrate-delete-company",
    `${foreignCompany.code} · ${foreignCompany.name}`,
  )
  await selectOption(
    page,
    "migrate-delete-target",
    `${target.code} · ${target.name} (${zhCN.administrative.active})`,
  )
  await page.getByTestId("cancel-delete-cost-center").click()
  await expect(costCenterNode(page, source.code)).toBeVisible()

  await openCostCenterActions(page, source.code)
  await page.getByTestId("delete-cost-center").click()
  await page.getByTestId("cost-center-delete-mode").click()
  await page
    .getByRole("option", { name: zhCN.costCenters.delete.modeMigrate })
    .click()
  await selectOption(
    page,
    "migrate-delete-company",
    `${foreignCompany.code} · ${foreignCompany.name}`,
  )
  await selectOption(
    page,
    "migrate-delete-target",
    `${target.code} · ${target.name} (${zhCN.administrative.active})`,
  )
  await page.getByTestId("confirm-delete-cost-center").click()
  await expectErrorToast(page, zhCN.errors.COST_CENTER_DELETE_PROTECTED)
  await expect(costCenterNode(page, source.code)).toBeVisible()
  await page.getByTestId("cancel-delete-cost-center").click()

  // A second attempt only works after the snapshot reference is gone.
  await EmployeesService.correctEmployeeSnapshot({
    path: { employee_id: leaving.id },
    body: { cost_center_id: target.id, version: leaving.version + 1 },
  })

  await openCostCenterActions(page, source.code)
  await page.getByTestId("delete-cost-center").click()
  await page.getByTestId("cost-center-delete-mode").click()
  await page
    .getByRole("option", { name: zhCN.costCenters.delete.modeMigrate })
    .click()
  await selectOption(
    page,
    "migrate-delete-company",
    `${foreignCompany.code} · ${foreignCompany.name}`,
  )
  await selectOption(
    page,
    "migrate-delete-target",
    `${target.code} · ${target.name} (${zhCN.administrative.active})`,
  )
  await page.getByTestId("confirm-delete-cost-center").click()
  await expect(page.getByTestId("cost-center-deleted-toast")).toBeVisible()
  await expect(costCenterNode(page, source.code)).toHaveCount(0)

  await page.reload()
  await expect(page.getByTestId("cost-centers-ready")).toBeVisible()
  await expect(costCenterNode(page, source.code)).toHaveCount(0)
  await openCompany(page, foreignCompany)
  await expect(costCenterNode(page, target.code)).toBeVisible()
  await openCompany(page, homeCompany)
  await expect(costCenterNode(page, source.code)).toHaveCount(0)

  const workingAfter = await EmployeesService.readEmployee({
    path: { employee_id: working.id },
  })
  expect(workingAfter.data.cost_center?.id).toBe(target.id)
  expect(workingAfter.data.version).toBe(working.version + 1)
  const leavingAfter = await EmployeesService.readEmployee({
    path: { employee_id: leaving.id },
  })
  expect(leavingAfter.data.cost_center?.id).toBe(target.id)
  expect(leavingAfter.data.status).toBe("terminated")
})

test("Migrate-and-delete to unassigned target shows localized copy in both languages", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`MDEL-UN-${randomUserCode()}`)
  const source = await createCostCenter(
    company,
    `MDEL-UN-SRC-${randomUserCode()}`,
  )
  await openCompany(page, company)

  await openCostCenterActions(page, source.code)
  await page.getByTestId("delete-cost-center").click()
  await expect(page.getByTestId("cost-center-delete-mode")).toContainText(
    zhCN.costCenters.delete.modePlain,
  )
  await page.getByTestId("cost-center-delete-mode").click()
  await page
    .getByRole("option", { name: zhCN.costCenters.delete.modeMigrate })
    .click()
  await expect(page.getByTestId("migrate-delete-target")).toContainText(
    zhCN.costCenters.delete.targetUnassigned,
  )
  await expect(page.getByTestId("confirm-delete-cost-center")).toHaveText(
    zhCN.costCenters.delete.migrateConfirm,
  )
  await page.getByTestId("cancel-delete-cost-center").click()
  await expect(page.getByTestId("cancel-delete-cost-center")).toHaveCount(0)
  await page.keyboard.press("Escape")
  await expect(page.getByTestId("delete-cost-center")).toHaveCount(0)

  await page.getByTestId("language-button").click()
  await page.getByTestId("language-en").click()
  await openCostCenterActions(page, source.code)
  await page.getByTestId("delete-cost-center").click()
  await expect(page.getByTestId("cost-center-delete-mode")).toContainText(
    en.costCenters.delete.modePlain,
  )
  await page.getByTestId("cost-center-delete-mode").click()
  await page
    .getByRole("option", { name: en.costCenters.delete.modeMigrate })
    .click()
  await expect(page.getByTestId("migrate-delete-target")).toContainText(
    en.costCenters.delete.targetUnassigned,
  )
  await expect(page.getByTestId("confirm-delete-cost-center")).toHaveText(
    en.costCenters.delete.migrateConfirm,
  )
})

async function readCostCenter(companyId: string, code: string) {
  return (
    await CostCentersService.readCostCenterByCode({
      query: { company_id: companyId, code },
    })
  ).data
}

test("Every costCenter action and backend error has Chinese and English copy", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`I18N-${randomUserCode()}`)
  const root = await createCostCenter(company, `I18N-ROOT-${randomUserCode()}`)
  await openCompany(page, company)

  await openCostCenterActions(page, root.code)
  await expect(page.getByTestId("edit-cost-center")).toHaveText(
    zhCN.costCenters.edit.title,
  )
  await expect(page.getByTestId("correct-cost-center-code")).toHaveText(
    zhCN.costCenters.correctCode.title,
  )
  await expect(page.getByTestId("move-cost-center")).toHaveText(
    zhCN.costCenters.move.title,
  )
  await expect(page.getByTestId("deactivate-cost-center")).toHaveText(
    zhCN.costCenters.deactivate.title,
  )
  await expect(page.getByTestId("delete-cost-center")).toHaveText(
    zhCN.costCenters.delete.title,
  )
  await page.keyboard.press("Escape")
  await expect(page.getByTestId("edit-cost-center")).toHaveCount(0)

  await page.getByTestId("language-button").click()
  await expect(page.getByTestId("language-en")).toBeVisible()
  await page.getByTestId("language-en").click()
  await expect(page.getByTestId("cost-center-tree-title")).toHaveText(
    en.costCenters.tree.title,
  )
  await expect(page.getByTestId("add-root-cost-center")).toHaveText(
    en.costCenters.add.rootTitle,
  )
  await openCostCenterActions(page, root.code)
  await expect(page.getByTestId("edit-cost-center")).toHaveText(
    en.costCenters.edit.title,
  )
  await expect(page.getByTestId("correct-cost-center-code")).toHaveText(
    en.costCenters.correctCode.title,
  )
  await expect(page.getByTestId("move-cost-center")).toHaveText(
    en.costCenters.move.title,
  )
  await expect(page.getByTestId("deactivate-cost-center")).toHaveText(
    en.costCenters.deactivate.title,
  )
  await expect(page.getByTestId("delete-cost-center")).toHaveText(
    en.costCenters.delete.title,
  )
  await page.keyboard.press("Escape")

  await page.getByTestId("add-root-cost-center").click()
  await page.getByTestId("cost-center-code-input").fill(root.code)
  await page.getByTestId("cost-center-name-input").fill("Duplicate code")
  await page.getByTestId("save-cost-center").click()
  await expectErrorToast(page, en.errors.COST_CENTER_CODE_CONFLICT)
  await page.getByTestId("cancel-create-cost-center").click()

  const errorCodes = [
    "COST_CENTER_NOT_FOUND",
    "COST_CENTER_CODE_CONFLICT",
    "COST_CENTER_VERSION_CONFLICT",
    "COST_CENTER_DELETE_PROTECTED",
    "COST_CENTER_PARENT_NOT_FOUND",
    "COST_CENTER_PARENT_INACTIVE",
    "COST_CENTER_COMPANY_MISMATCH",
    "COST_CENTER_CYCLE",
    "COST_CENTER_MIGRATION_TARGET_INVALID",
    "COST_CENTER_MIGRATION_TARGET_INACTIVE",
  ] as const
  for (const code of errorCodes) {
    expect(zhCN.errors[code]).toBeTruthy()
    expect(en.errors[code]).toBeTruthy()
    expect(zhCN.errors[code]).not.toBe(en.errors[code])
  }
})
