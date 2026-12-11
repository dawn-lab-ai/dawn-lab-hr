import { expect, type Page, test } from "@playwright/test"
import { AdministrativeService, type CompanyPublic } from "../src/client"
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
  await page.goto("/administrative")
  await expect(page.getByTestId("header-brand")).toBeVisible()
  await configureGeneratedApiClient(page)
}

async function createCompany(code: string, name = "远川科技") {
  return (await AdministrativeService.createCompany({ body: { code, name } }))
    .data
}

async function createDepartment(
  company: CompanyPublic,
  code: string,
  name = "远川研发",
  parentId: string | null = null,
  sortOrder = 0,
) {
  return (
    await AdministrativeService.createDepartment({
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

async function readDepartment(companyId: string, code: string) {
  return (
    await AdministrativeService.readDepartmentByCode({
      query: { company_id: companyId, code },
    })
  ).data
}

async function expectErrorToast(page: Page, message: string) {
  await expect(
    page.getByTestId("error-toast").filter({ hasText: message }),
  ).toBeVisible()
}

function departmentItem(page: Page, code: string) {
  return page.locator(
    `[data-testid="department-item"][data-department-code="${code}"]`,
  )
}

function departmentNode(page: Page, code: string) {
  return page.locator(
    `[data-testid="department-node"][data-department-code="${code}"]`,
  )
}

async function openCompany(page: Page, company: CompanyPublic) {
  await page.goto(`/administrative?company=${company.id}`)
  await expect(page.getByTestId("departments-ready")).toBeVisible()
  await expect(page.getByTestId("department-tree-company")).toHaveText(
    `${company.code} · ${company.name}`,
  )
  await expect(page.getByTestId("company-selector")).toContainText(company.code)
}

async function openDepartmentActions(page: Page, code: string) {
  await departmentNode(page, code).getByTestId("department-actions").click()
}

async function selectCompany(page: Page, company: CompanyPublic) {
  await page.getByTestId("company-selector").click()
  await page
    .getByRole("option", {
      name: `${company.code} · ${company.name}`,
      exact: true,
    })
    .click()
  await expect(page).toHaveURL(`/administrative?company=${company.id}`)
  await expect(page.getByTestId("departments-ready")).toBeVisible()
}

async function createDepartmentThroughUi({
  page,
  parentCode,
  code,
  name,
  sortOrder = "0",
}: {
  page: Page
  parentCode?: string
  code: string
  name: string
  sortOrder?: string
}) {
  if (parentCode) {
    await departmentNode(page, parentCode)
      .getByTestId("add-child-department")
      .click()
  } else {
    await page.getByTestId("add-root-department").click()
  }
  await page.getByTestId("department-code-input").fill(code)
  await page.getByTestId("department-name-input").fill(name)
  await page.getByTestId("department-sort-order-input").fill(sortOrder)
  await page.getByTestId("save-department").click()
  await expect(
    page.getByTestId("department-created-toast").last(),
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
  const firstRoot = await createDepartment(first, `A-ROOT-${randomUserCode()}`)
  const secondRoot = await createDepartment(
    second,
    `B-ROOT-${randomUserCode()}`,
  )
  await page.goto("/administrative")

  await expect(page.getByTestId("no-company-selected")).toBeVisible()
  await expect(page.getByTestId("department-section")).toHaveCount(0)
  await selectCompany(page, first)
  await expect(departmentNode(page, firstRoot.code)).toBeVisible()
  await expect(departmentNode(page, secondRoot.code)).toHaveCount(0)
  await expect(page.getByTestId("header-company-status")).toHaveText(
    zhCN.administrative.active,
  )

  await page.reload()
  await expect(page).toHaveURL(`/administrative?company=${first.id}`)
  await expect(departmentNode(page, firstRoot.code)).toBeVisible()
  await selectCompany(page, second)
  await expect(departmentNode(page, secondRoot.code)).toBeVisible()

  await page.goBack()
  await expect(page).toHaveURL(`/administrative?company=${first.id}`)
  await expect(departmentNode(page, firstRoot.code)).toBeVisible()
  await page.goForward()
  await expect(page).toHaveURL(`/administrative?company=${second.id}`)
  await expect(departmentNode(page, secondRoot.code)).toBeVisible()

  await page.getByTestId("reset-company-filter").click()
  await expect(page).toHaveURL("/administrative")
  await expect(page.getByTestId("no-company-selected")).toBeVisible()
  await expect(page.getByTestId("reset-company-filter")).toHaveCount(0)
  await page.goBack()
  await expect(page).toHaveURL(`/administrative?company=${second.id}`)
  await expect(departmentNode(page, secondRoot.code)).toBeVisible()

  await page.goto("/administrative?company=not-a-uuid")
  await expect(page.getByTestId("no-company-selected")).toBeVisible()
  await expect(page.getByTestId("department-section")).toHaveCount(0)
  await expect(page.getByTestId("reset-company-filter")).toHaveCount(0)
})

test("Root and arbitrary child creation, sorting, cancellation, and refresh persist", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`TREE-${randomUserCode()}`)
  await openCompany(page, company)
  await expect(page.getByTestId("department-item")).toHaveCount(0)

  const cancelledCode = `CANCEL-${randomUserCode()}`
  await page.getByTestId("add-root-department").click()
  await page.getByTestId("department-code-input").fill(cancelledCode)
  await page.getByTestId("department-name-input").fill("不保存的部门")
  await page.getByTestId("cancel-create-department").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await expect(departmentNode(page, cancelledCode)).toHaveCount(0)

  const laterRootCode = `ROOT-20-${randomUserCode()}`
  const earlierRootCode = `ROOT-10-${randomUserCode()}`
  await createDepartmentThroughUi({
    page,
    code: laterRootCode,
    name: "后排序根部门",
    sortOrder: "20",
  })
  await createDepartmentThroughUi({
    page,
    code: earlierRootCode,
    name: "先排序根部门",
    sortOrder: "10",
  })
  const roots = page.locator(
    '[data-testid="department-tree"] > [data-testid="department-item"]',
  )
  await expect(roots.nth(0)).toHaveAttribute(
    "data-department-code",
    earlierRootCode,
  )
  await expect(roots.nth(1)).toHaveAttribute(
    "data-department-code",
    laterRootCode,
  )
  const laterRoot = await readDepartment(company.id, laterRootCode)

  const childCode = `CHILD-${randomUserCode()}`
  await createDepartmentThroughUi({
    page,
    parentCode: laterRootCode,
    code: childCode,
    name: "一级下级",
    sortOrder: "-1",
  })
  await expect(departmentItem(page, childCode)).toHaveAttribute(
    "data-parent-id",
    laterRoot.id,
  )
  const child = await readDepartment(company.id, childCode)
  const grandchildCode = `GRAND-${randomUserCode()}`
  await createDepartmentThroughUi({
    page,
    parentCode: childCode,
    code: grandchildCode,
    name: "二级下级",
  })
  await expect(departmentItem(page, grandchildCode)).toHaveAttribute(
    "data-parent-id",
    child.id,
  )

  await page.reload()
  await expect(page.getByTestId("departments-ready")).toBeVisible()
  await expect(departmentNode(page, earlierRootCode)).toBeVisible()
  await expect(departmentItem(page, childCode)).toHaveAttribute(
    "data-parent-id",
    laterRoot.id,
  )
  await expect(departmentItem(page, grandchildCode)).toHaveAttribute(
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
  await createDepartment(company, originalCode, "原部门名称", null, 2)
  await openCompany(page, company)

  await openDepartmentActions(page, originalCode)
  await page.getByTestId("edit-department").click()
  await page.getByTestId("edit-department-name-input").fill("取消的名称")
  await page.getByTestId("edit-department-sort-order-input").fill("99")
  await page.getByTestId("cancel-edit-department").click()
  await expect(departmentNode(page, originalCode)).toContainText("原部门名称")
  await expect(departmentNode(page, originalCode)).not.toContainText(
    "取消的名称",
  )

  await openDepartmentActions(page, originalCode)
  await page.getByTestId("edit-department").click()
  await page.getByTestId("edit-department-name-input").fill("星澜研发")
  await page.getByTestId("edit-department-sort-order-input").fill("7")
  await page.getByTestId("save-edit-department").click()
  await expect(page.getByTestId("department-updated-toast")).toBeVisible()
  await expect(departmentNode(page, originalCode)).toContainText("星澜研发")
  await expect(departmentNode(page, originalCode)).toContainText(
    zhCN.administrative.departments.tree.sortOrder.replace("{{order}}", "7"),
  )

  await openDepartmentActions(page, originalCode)
  await page.getByTestId("correct-department-code").click()
  await page.getByTestId("department-code-correction-input").fill(correctedCode)
  await page.getByTestId("cancel-correct-department-code").click()
  await expect(departmentNode(page, originalCode)).toBeVisible()

  await openDepartmentActions(page, originalCode)
  await page.getByTestId("correct-department-code").click()
  await page.getByTestId("department-code-correction-input").fill(correctedCode)
  await page.getByTestId("save-department-code").click()
  await expect(
    page.getByTestId("department-code-corrected-toast"),
  ).toBeVisible()
  await expect(departmentNode(page, originalCode)).toHaveCount(0)
  await expect(departmentNode(page, correctedCode)).toContainText("星澜研发")

  await page.reload()
  await expect(page.getByTestId("departments-ready")).toBeVisible()
  await expect(departmentNode(page, correctedCode)).toContainText("星澜研发")
  await expect(departmentNode(page, correctedCode)).toContainText("7")
})

test("Parent moves exclude self and descendants, protect inactive parents, and preserve the subtree", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`MOVE-${randomUserCode()}`)
  const rootA = await createDepartment(
    company,
    `MOVE-A-${randomUserCode()}`,
    "原上级",
  )
  const rootB = await createDepartment(
    company,
    `MOVE-B-${randomUserCode()}`,
    "新上级",
  )
  const child = await createDepartment(
    company,
    `MOVE-CHILD-${randomUserCode()}`,
    "移动部门",
    rootA.id,
  )
  const grandchild = await createDepartment(
    company,
    `MOVE-GRAND-${randomUserCode()}`,
    "随动下级",
    child.id,
  )
  const inactive = await createDepartment(
    company,
    `MOVE-INACTIVE-${randomUserCode()}`,
    "停用候选",
  )
  await AdministrativeService.deactivateDepartment({
    path: { department_id: inactive.id },
    body: { version: inactive.version },
  })
  await openCompany(page, company)

  await openDepartmentActions(page, child.code)
  await page.getByTestId("move-department").click()
  await page.getByTestId("move-department-parent").click()
  await expect(
    page.locator(
      `[data-testid="move-parent-option"][data-department-id="${child.id}"]`,
    ),
  ).toHaveCount(0)
  await expect(
    page.locator(
      `[data-testid="move-parent-option"][data-department-id="${grandchild.id}"]`,
    ),
  ).toHaveCount(0)
  await expect(
    page.locator(
      `[data-testid="move-parent-option"][data-department-id="${rootA.id}"]`,
    ),
  ).toBeEnabled()
  await expect(
    page.locator(
      `[data-testid="move-parent-option"][data-department-id="${inactive.id}"]`,
    ),
  ).toBeDisabled()
  await page
    .locator(
      `[data-testid="move-parent-option"][data-department-id="${rootA.id}"]`,
    )
    .click()
  await page.getByTestId("cancel-move-department").click()
  await expect(departmentItem(page, child.code)).toHaveAttribute(
    "data-parent-id",
    rootA.id,
  )

  await openDepartmentActions(page, child.code)
  await page.getByTestId("move-department").click()
  await page.getByTestId("move-department-parent").click()
  await page
    .locator(
      `[data-testid="move-parent-option"][data-department-id="${rootB.id}"]`,
    )
    .click()
  await page.getByTestId("confirm-move-department").click()
  await expect(page.getByTestId("department-moved-toast")).toBeVisible()
  await expect(departmentItem(page, child.code)).toHaveAttribute(
    "data-parent-id",
    rootB.id,
  )
  await expect(departmentItem(page, grandchild.code)).toHaveAttribute(
    "data-parent-id",
    child.id,
  )

  await AdministrativeService.deactivateDepartment({
    path: { department_id: rootB.id },
    body: { version: rootB.version },
  })
  await page.reload()
  await expect(page.getByTestId("departments-ready")).toBeVisible()
  await openDepartmentActions(page, child.code)
  await page.getByTestId("move-department").click()
  await page.getByTestId("move-department-parent").click()
  await expect(
    page.locator(
      `[data-testid="move-parent-option"][data-department-id="${rootB.id}"]`,
    ),
  ).toBeEnabled()
  await page
    .locator(
      `[data-testid="move-parent-option"][data-department-id="${rootB.id}"]`,
    )
    .click()
  await page.getByTestId("cancel-move-department").click()

  await openDepartmentActions(page, child.code)
  await page.getByTestId("move-department").click()
  await page.getByTestId("move-department-parent").click()
  await page.getByTestId("move-department-root").click()
  await page.getByTestId("confirm-move-department").click()
  await expect(page.getByTestId("department-moved-toast").last()).toBeVisible()
  await expect(departmentItem(page, child.code)).not.toHaveAttribute(
    "data-parent-id",
    /.+/,
  )
  await page.reload()
  await expect(page.getByTestId("departments-ready")).toBeVisible()
  await expect(departmentItem(page, grandchild.code)).toHaveAttribute(
    "data-parent-id",
    child.id,
  )
})

test("Department status changes and leaf deletion require confirmation and persist", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`STATUS-${randomUserCode()}`)
  const root = await createDepartment(
    company,
    `STATUS-ROOT-${randomUserCode()}`,
  )
  const leaf = await createDepartment(
    company,
    `STATUS-LEAF-${randomUserCode()}`,
    "叶部门",
    root.id,
  )
  await openCompany(page, company)

  await openDepartmentActions(page, root.code)
  await expect(page.getByTestId("delete-department")).toBeDisabled()
  await page.keyboard.press("Escape")
  await expect(page.getByTestId("delete-department")).toHaveCount(0)

  await openDepartmentActions(page, leaf.code)
  await page.getByTestId("deactivate-department").click()
  await page.getByTestId("cancel-deactivate-department").click()
  await expect(departmentNode(page, leaf.code)).toContainText(
    zhCN.administrative.active,
  )
  await openDepartmentActions(page, leaf.code)
  await page.getByTestId("deactivate-department").click()
  await page.getByTestId("confirm-deactivate-department").click()
  await expect(page.getByTestId("department-deactivated-toast")).toBeVisible()
  await expect(departmentNode(page, leaf.code)).toContainText(
    zhCN.administrative.inactive,
  )
  await page.reload()
  await expect(page.getByTestId("departments-ready")).toBeVisible()
  await expect(departmentNode(page, leaf.code)).toContainText(
    zhCN.administrative.inactive,
  )

  await openDepartmentActions(page, leaf.code)
  await page.getByTestId("reactivate-department").click()
  await page.getByTestId("cancel-reactivate-department").click()
  await expect(departmentNode(page, leaf.code)).toContainText(
    zhCN.administrative.inactive,
  )
  await openDepartmentActions(page, leaf.code)
  await page.getByTestId("reactivate-department").click()
  await page.getByTestId("confirm-reactivate-department").click()
  await expect(page.getByTestId("department-reactivated-toast")).toBeVisible()
  await expect(departmentNode(page, leaf.code)).toContainText(
    zhCN.administrative.active,
  )

  await openDepartmentActions(page, leaf.code)
  await page.getByTestId("delete-department").click()
  await page.getByTestId("cancel-delete-department").click()
  await expect(departmentNode(page, leaf.code)).toBeVisible()
  await openDepartmentActions(page, leaf.code)
  await page.getByTestId("delete-department").click()
  await page.getByTestId("confirm-delete-department").click()
  await expect(page.getByTestId("department-deleted-toast")).toBeVisible()
  await expect(departmentNode(page, leaf.code)).toHaveCount(0)
  await page.reload()
  await expect(page.getByTestId("departments-ready")).toBeVisible()
  await expect(departmentNode(page, leaf.code)).toHaveCount(0)
  await expect(departmentNode(page, root.code)).toBeVisible()
})

test("Real backend conflicts show localized errors and invalidate the current tree", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`ERROR-${randomUserCode()}`)
  const root = await createDepartment(
    company,
    `ERROR-ROOT-${randomUserCode()}`,
    "原部门名称",
  )
  await openCompany(page, company)

  await page.getByTestId("add-root-department").click()
  await page.getByTestId("department-code-input").fill(root.code.toUpperCase())
  await page.getByTestId("department-name-input").fill("重复编码")
  await page.getByTestId("save-department").click()
  await expectErrorToast(page, zhCN.errors.ADMIN_ORG_DEPARTMENT_CODE_CONFLICT)
  await page.getByTestId("cancel-create-department").click()

  await openDepartmentActions(page, root.code)
  await page.getByTestId("edit-department").click()
  await page.getByTestId("edit-department-name-input").fill("页面修改")
  await AdministrativeService.updateDepartment({
    path: { department_id: root.id },
    body: { name: "并发修改", sort_order: 3, version: root.version },
  })
  await page.getByTestId("save-edit-department").click()
  await expectErrorToast(
    page,
    zhCN.errors.ADMIN_ORG_DEPARTMENT_VERSION_CONFLICT,
  )
  await page.getByTestId("cancel-edit-department").click()
  await expect(departmentNode(page, root.code)).toContainText("并发修改")

  await openDepartmentActions(page, root.code)
  await page.getByTestId("delete-department").click()
  const child = await createDepartment(
    company,
    `ERROR-CHILD-${randomUserCode()}`,
    "并发新增下级",
    root.id,
  )
  await page.getByTestId("confirm-delete-department").click()
  await expectErrorToast(
    page,
    zhCN.errors.ADMIN_ORG_DEPARTMENT_DELETE_PROTECTED,
  )
  await page.getByTestId("cancel-delete-department").click()
  await expect(departmentNode(page, root.code)).toBeVisible()
  await expect(departmentNode(page, child.code)).toBeVisible()

  const blockedCode = `ERROR-BLOCKED-${randomUserCode()}`
  await departmentNode(page, child.code)
    .getByTestId("add-child-department")
    .click()
  await page.getByTestId("department-code-input").fill(blockedCode)
  await page.getByTestId("department-name-input").fill("停用父级的新下级")
  await AdministrativeService.deactivateDepartment({
    path: { department_id: child.id },
    body: { version: child.version },
  })
  await page.getByTestId("save-department").click()
  await expectErrorToast(page, zhCN.errors.ADMIN_ORG_DEPARTMENT_PARENT_INACTIVE)
  await page.getByTestId("cancel-create-department").click()
  await expect(departmentNode(page, blockedCode)).toHaveCount(0)
  await expect(
    departmentNode(page, child.code).getByTestId("add-child-department"),
  ).toBeDisabled()
})

test("Every department action and backend error has Chinese and English copy", async ({
  page,
}) => {
  await bootstrap(page)
  const company = await createCompany(`I18N-${randomUserCode()}`)
  const root = await createDepartment(company, `I18N-ROOT-${randomUserCode()}`)
  await openCompany(page, company)

  await openDepartmentActions(page, root.code)
  await expect(page.getByTestId("edit-department")).toHaveText(
    zhCN.administrative.departments.edit.title,
  )
  await expect(page.getByTestId("correct-department-code")).toHaveText(
    zhCN.administrative.departments.correctCode.title,
  )
  await expect(page.getByTestId("move-department")).toHaveText(
    zhCN.administrative.departments.move.title,
  )
  await expect(page.getByTestId("deactivate-department")).toHaveText(
    zhCN.administrative.departments.deactivate.title,
  )
  await expect(page.getByTestId("delete-department")).toHaveText(
    zhCN.administrative.departments.delete.title,
  )
  await page.keyboard.press("Escape")
  await expect(page.getByTestId("edit-department")).toHaveCount(0)

  await page.getByTestId("language-button").click()
  await expect(page.getByTestId("language-en")).toBeVisible()
  await page.getByTestId("language-en").click()
  await expect(page.getByTestId("department-tree-title")).toHaveText(
    en.administrative.departments.tree.title,
  )
  await expect(page.getByTestId("add-root-department")).toHaveText(
    en.administrative.departments.add.rootTitle,
  )
  await openDepartmentActions(page, root.code)
  await expect(page.getByTestId("edit-department")).toHaveText(
    en.administrative.departments.edit.title,
  )
  await expect(page.getByTestId("correct-department-code")).toHaveText(
    en.administrative.departments.correctCode.title,
  )
  await expect(page.getByTestId("move-department")).toHaveText(
    en.administrative.departments.move.title,
  )
  await expect(page.getByTestId("deactivate-department")).toHaveText(
    en.administrative.departments.deactivate.title,
  )
  await expect(page.getByTestId("delete-department")).toHaveText(
    en.administrative.departments.delete.title,
  )
  await page.keyboard.press("Escape")

  await page.getByTestId("add-root-department").click()
  await page.getByTestId("department-code-input").fill(root.code)
  await page.getByTestId("department-name-input").fill("Duplicate code")
  await page.getByTestId("save-department").click()
  await expectErrorToast(page, en.errors.ADMIN_ORG_DEPARTMENT_CODE_CONFLICT)
  await page.getByTestId("cancel-create-department").click()

  const errorCodes = [
    "ADMIN_ORG_DEPARTMENT_NOT_FOUND",
    "ADMIN_ORG_DEPARTMENT_CODE_CONFLICT",
    "ADMIN_ORG_DEPARTMENT_VERSION_CONFLICT",
    "ADMIN_ORG_DEPARTMENT_DELETE_PROTECTED",
    "ADMIN_ORG_DEPARTMENT_PARENT_NOT_FOUND",
    "ADMIN_ORG_DEPARTMENT_PARENT_INACTIVE",
    "ADMIN_ORG_DEPARTMENT_COMPANY_MISMATCH",
    "ADMIN_ORG_DEPARTMENT_CYCLE",
  ] as const
  for (const code of errorCodes) {
    expect(zhCN.errors[code]).toBeTruthy()
    expect(en.errors[code]).toBeTruthy()
    expect(zhCN.errors[code]).not.toBe(en.errors[code])
  }
})
