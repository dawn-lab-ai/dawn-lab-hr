import {
  Building2,
  Check,
  ChevronRight,
  Network,
  Save,
  SlidersHorizontal,
  UsersRound,
  X,
} from "lucide-react"
import { useEffect } from "react"

import { Logo } from "@/components/Common/Logo"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import {
  centerPathLabel,
  companies,
  costCenters,
  filterEmployees,
  getCostCenter,
  getEmployee,
  type VariantProps,
} from "./data"
import { EmployeeCrudActions, NewEmployeeButton } from "./EmployeeCrudDialogs"
import {
  AdminDepartmentSelect,
  CapabilityPreview,
  CostCenterFilterSelect,
  CostCenterLabel,
  capabilityItems,
  EmployeeAvatar,
  EmployeeStatusBadge,
  HeaderCompanyFilters,
  PrototypeMark,
} from "./shared"

// Three variants of basic management, switchable via ?variant=, on /prototype/basic-management.
export function VariantC({
  search,
  employees,
  updateSearch,
  closeEditor,
  saveAssignment,
  openEmployeeEditor,
  openEmployeeDelete,
}: VariantProps) {
  const visibleEmployees = filterEmployees(employees, search)
  const selectedEmployee = getEmployee(visibleEmployees, search.employeeId)
  const currentEmployee = selectedEmployee ?? visibleEmployees[0]
  const editorCenters = costCenters.filter(
    (center) => center.company === search.editorCompany,
  )
  const draftCenter = getCostCenter(search.centerDraft)
  const activeCapability = capabilityItems.find(
    (item) => item.key === search.page,
  )

  useEffect(() => {
    if (search.page !== "employees") return

    const fallbackId = currentEmployee?.id ?? ""
    if (fallbackId !== search.employeeId) {
      updateSearch({ employeeId: fallbackId, editor: false })
    }
  }, [currentEmployee?.id, search.employeeId, search.page, updateSearch])

  return (
    <div
      className="min-h-screen bg-background pb-44 text-foreground"
      data-testid="variant-c"
    >
      <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b bg-background/95 px-4 backdrop-blur md:px-6">
        <div className="flex min-w-0 items-center gap-4">
          <Logo asLink={false} />
          <div className="hidden items-center gap-2 border-l pl-4 text-sm sm:flex">
            <span className="text-muted-foreground">基础管理</span>
            <ChevronRight className="size-4 text-muted-foreground" />
            <span className="truncate font-medium">
              {activeCapability?.label}
            </span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <HeaderCompanyFilters search={search} updateSearch={updateSearch} />
          <Badge variant="outline" className="hidden md:inline-flex">
            设计 C · 双维度主从台
          </Badge>
          <PrototypeMark />
        </div>
      </header>

      <div className="flex items-start">
        <aside
          className="sticky top-16 flex h-[calc(100vh-4rem)] w-16 shrink-0 flex-col items-center border-r bg-sidebar py-4"
          data-testid="capability-rail-c"
        >
          <nav
            aria-label="基础管理能力"
            className="flex w-full flex-col items-center gap-2"
          >
            {capabilityItems.map((item) => {
              const active = search.page === item.key
              return (
                <button
                  type="button"
                  key={item.key}
                  title={`${item.label} · ${item.description}`}
                  aria-label={item.label}
                  aria-current={active ? "page" : undefined}
                  onClick={() =>
                    updateSearch({ page: item.key, editor: false })
                  }
                  className={cn(
                    "relative flex size-11 items-center justify-center rounded-xl transition-colors",
                    active
                      ? "bg-sidebar-accent text-sidebar-primary"
                      : "text-muted-foreground hover:bg-sidebar-accent/60 hover:text-foreground",
                  )}
                >
                  <item.icon className="size-5" />
                  {active && (
                    <span className="absolute -left-2.5 h-5 w-1 rounded-r-full bg-sidebar-primary" />
                  )}
                </button>
              )
            })}
          </nav>
          <div className="mt-auto flex size-8 items-center justify-center rounded-full border text-xs font-semibold text-muted-foreground">
            C
          </div>
        </aside>

        <main className="min-w-0 flex-1 p-4 md:p-6">
          {search.page === "employees" ? (
            <div className="mx-auto max-w-[1600px] space-y-5">
              <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                <div>
                  <h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight">
                    <UsersRound className="size-6 text-primary-text" />
                    员工双维度主从台
                  </h1>
                  <p className="mt-1 text-sm text-muted-foreground">
                    左侧定位员工，右侧同时查看行政归属与成本归属。
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <NewEmployeeButton
                    onClick={() => openEmployeeEditor("create")}
                  />
                  <Badge variant="outline" className="w-fit gap-1.5">
                    <SlidersHorizontal />
                    双条件按 AND 查询
                  </Badge>
                </div>
              </div>

              <section
                className="rounded-lg border bg-card p-4 shadow-xs"
                data-testid="scope-bar-c"
              >
                <div className="grid items-end gap-3 md:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)_auto]">
                  <AdminDepartmentSelect
                    company={search.employeeAdminCompany}
                    value={search.employeeAdminDepartment}
                    onChange={(value) =>
                      updateSearch({ employeeAdminDepartment: value })
                    }
                  />
                  <div className="flex h-9 items-center justify-center">
                    <span className="rounded-full border bg-muted/40 px-2.5 py-1 text-[10px] font-bold tracking-widest text-muted-foreground">
                      AND
                    </span>
                  </div>
                  <CostCenterFilterSelect
                    company={search.employeeCostCompany}
                    value={search.employeeCostCenter}
                    disabled={search.employeeCostStatus === "unassigned"}
                    onChange={(value) =>
                      updateSearch({ employeeCostCenter: value })
                    }
                  />
                  <div className="space-y-1.5">
                    <span className="block text-xs font-medium text-muted-foreground">
                      成本状态
                    </span>
                    <div className="flex h-9 rounded-md border bg-background p-1">
                      {(["all", "unassigned"] as const).map((status) => (
                        <button
                          type="button"
                          key={status}
                          data-testid={`cost-status-c-${status}`}
                          aria-pressed={search.employeeCostStatus === status}
                          onClick={() =>
                            updateSearch({
                              employeeCostStatus: status,
                              employeeCostCenter:
                                status === "unassigned"
                                  ? ""
                                  : search.employeeCostCenter,
                            })
                          }
                          className={cn(
                            "whitespace-nowrap rounded px-3 text-xs transition-colors",
                            search.employeeCostStatus === status
                              ? "bg-secondary font-medium text-foreground shadow-xs"
                              : "text-muted-foreground hover:text-foreground",
                          )}
                        >
                          {status === "all" ? "全部" : "仅未分配"}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t pt-3 text-xs text-muted-foreground">
                  <span>
                    行政：{search.employeeAdminCompany || "全部公司"} /
                    {search.employeeAdminDepartment.split("/").pop() ||
                      "全部部门"}{" "}
                    · 成本：{search.employeeCostCompany || "全部公司"} /
                    {search.employeeCostCenter || "全部成本中心"} · 状态：
                    {search.employeeCostStatus === "all" ? "全部" : "仅未分配"}
                  </span>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() =>
                      updateSearch({
                        employeeAdminCompany: "",
                        employeeAdminDepartment: "",
                        employeeCostCompany: "",
                        employeeCostCenter: "",
                        employeeCostStatus: "all",
                      })
                    }
                  >
                    重置双维度范围
                  </Button>
                </div>
              </section>

              <div className="grid items-start gap-5 lg:grid-cols-[300px_minmax(0,1fr)]">
                <section
                  className="overflow-hidden rounded-lg border bg-card"
                  data-testid="employee-results-c"
                >
                  <div className="flex items-center justify-between border-b px-4 py-3">
                    <div>
                      <h2 className="text-sm font-semibold">员工结果</h2>
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        选择后在右侧查看
                      </p>
                    </div>
                    <Badge variant="secondary">
                      {visibleEmployees.length} 人
                    </Badge>
                  </div>
                  <div className="max-h-[680px] divide-y overflow-y-auto">
                    {visibleEmployees.map((employee) => {
                      const active = currentEmployee?.id === employee.id
                      const center = getCostCenter(employee.costCenterCode)
                      return (
                        <div
                          key={employee.id}
                          data-testid={`employee-c-${employee.id}`}
                        >
                          <button
                            type="button"
                            data-testid={`employee-option-c-${employee.id}`}
                            aria-pressed={active}
                            onClick={() =>
                              updateSearch({
                                employeeId: employee.id,
                                editor: false,
                              })
                            }
                            className={cn(
                              "flex w-full items-start gap-3 border-l-2 border-transparent px-3 py-3 text-left transition-colors hover:bg-muted/30",
                              active && "border-primary bg-primary/5",
                            )}
                          >
                            <EmployeeAvatar
                              name={employee.name}
                              className="mt-0.5"
                            />
                            <span className="min-w-0 flex-1">
                              <span className="flex items-center justify-between gap-2">
                                <span className="font-medium">
                                  {employee.name}
                                </span>
                                <EmployeeStatusBadge status={employee.status} />
                              </span>
                              <span className="mt-0.5 block text-xs text-muted-foreground">
                                {employee.id} · {employee.department}
                              </span>
                              <span className="mt-2 block truncate text-xs text-muted-foreground">
                                {employee.adminCompany}
                              </span>
                              <span className="mt-1 flex items-center gap-1.5 text-xs">
                                <Network className="size-3 shrink-0 text-amber-600 dark:text-amber-400" />
                                <span
                                  className={cn(
                                    "truncate",
                                    !center && "text-muted-foreground",
                                  )}
                                >
                                  {center
                                    ? `${center.company} · ${center.name}`
                                    : "成本未分配"}
                                </span>
                              </span>
                            </span>
                            <ChevronRight
                              className={cn(
                                "mt-3 size-4 shrink-0 text-muted-foreground",
                                active && "text-primary-text",
                              )}
                            />
                          </button>
                        </div>
                      )
                    })}
                    {visibleEmployees.length === 0 && (
                      <div className="px-4 py-16 text-center text-sm text-muted-foreground">
                        没有符合当前双维度条件的员工
                      </div>
                    )}
                  </div>
                </section>

                <section
                  className="overflow-hidden rounded-lg border bg-card"
                  data-testid="employee-detail-c"
                >
                  {currentEmployee ? (
                    <>
                      <div className="flex flex-col justify-between gap-4 border-b bg-muted/20 p-5 sm:flex-row sm:items-center">
                        <div className="flex items-center gap-3">
                          <EmployeeAvatar
                            name={currentEmployee.name}
                            className="size-11 text-sm"
                          />
                          <div>
                            <div className="flex flex-wrap items-center gap-2">
                              <h2 className="text-lg font-semibold">
                                {currentEmployee.name}
                              </h2>
                              <EmployeeStatusBadge
                                status={currentEmployee.status}
                              />
                            </div>
                            <p className="mt-1 text-xs text-muted-foreground">
                              {currentEmployee.id} ·{" "}
                              {currentEmployee.department} ·{" "}
                              {currentEmployee.position}
                            </p>
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          <Badge variant="outline">主从详情</Badge>
                          <EmployeeCrudActions
                            employee={currentEmployee}
                            onEdit={() =>
                              openEmployeeEditor("edit", currentEmployee.id)
                            }
                            onDelete={() =>
                              openEmployeeDelete(currentEmployee.id)
                            }
                          />
                        </div>
                      </div>

                      <div className="grid gap-4 p-5 md:grid-cols-2">
                        <section className="rounded-lg border border-primary/20 bg-primary/[0.035] p-4">
                          <div className="flex items-center gap-2">
                            <Building2 className="size-4 text-primary-text" />
                            <h3 className="text-sm font-semibold">行政归属</h3>
                          </div>
                          <p className="mt-4 text-base font-medium">
                            {currentEmployee.adminCompany}
                          </p>
                          <dl className="mt-3 space-y-2 text-xs text-muted-foreground">
                            <div className="flex justify-between gap-3">
                              <dt>部门</dt>
                              <dd className="text-foreground">
                                {currentEmployee.department}
                              </dd>
                            </div>
                            <div className="flex justify-between gap-3">
                              <dt>职位</dt>
                              <dd className="text-foreground">
                                {currentEmployee.position}
                              </dd>
                            </div>
                          </dl>
                        </section>

                        <section className="rounded-lg border border-amber-500/20 bg-amber-500/[0.035] p-4">
                          <div className="flex items-center justify-between gap-3">
                            <div className="flex items-center gap-2">
                              <Network className="size-4 text-amber-600 dark:text-amber-400" />
                              <h3 className="text-sm font-semibold">
                                成本归属
                              </h3>
                            </div>
                          </div>
                          <div className="mt-4">
                            <CostCenterLabel
                              code={currentEmployee.costCenterCode}
                            />
                          </div>
                          <p className="mt-3 text-xs leading-5 text-muted-foreground">
                            成本公司独立于行政公司，可跨公司分配。
                          </p>
                        </section>
                      </div>

                      {search.editor && selectedEmployee && (
                        <div
                          className="border-t bg-muted/10"
                          data-testid="editor-c"
                        >
                          <div className="flex items-start justify-between gap-4 border-b px-5 py-4">
                            <div>
                              <p className="text-xs font-medium text-primary-text">
                                内联成本归属维护
                              </p>
                              <h3 className="mt-1 font-semibold">
                                为 {selectedEmployee.name} 浏览成本中心
                              </h3>
                              <p className="mt-1 text-xs text-muted-foreground">
                                初始公司来自当前成本中心；切换公司会清空中心草稿。
                              </p>
                            </div>
                            <Button
                              variant="ghost"
                              size="icon"
                              onClick={closeEditor}
                            >
                              <X />
                              <span className="sr-only">关闭成本归属维护</span>
                            </Button>
                          </div>

                          <div className="grid gap-4 p-5 md:grid-cols-2 2xl:grid-cols-[180px_minmax(0,1fr)_220px]">
                            <section className="overflow-hidden rounded-lg border bg-background">
                              <div className="border-b bg-muted/30 px-3 py-2.5">
                                <p className="text-xs font-semibold">
                                  1 · 成本中心所属公司
                                </p>
                              </div>
                              <div className="divide-y">
                                {companies.map((company) => {
                                  const active =
                                    search.editorCompany === company.name
                                  return (
                                    <button
                                      type="button"
                                      key={company.code}
                                      data-testid={`editor-company-c-${company.code}`}
                                      aria-pressed={active}
                                      onClick={() =>
                                        updateSearch({
                                          editorCompany: company.name,
                                          centerDraft: "none",
                                        })
                                      }
                                      className={cn(
                                        "flex w-full items-center gap-2 px-3 py-3 text-left hover:bg-muted/40",
                                        active && "bg-primary/5",
                                      )}
                                    >
                                      <Building2 className="size-4 shrink-0 text-muted-foreground" />
                                      <span className="min-w-0 flex-1">
                                        <span className="block text-sm font-medium">
                                          {company.name}
                                        </span>
                                        <code className="text-xs text-muted-foreground">
                                          {company.code}
                                        </code>
                                      </span>
                                      {active && (
                                        <Check className="size-4 shrink-0 text-primary-text" />
                                      )}
                                    </button>
                                  )
                                })}
                              </div>
                            </section>

                            <section className="overflow-hidden rounded-lg border bg-background">
                              <div className="flex items-center justify-between gap-2 border-b bg-muted/30 px-3 py-2.5">
                                <p className="text-xs font-semibold">
                                  2 · 成本中心层级 / 路径
                                </p>
                                {search.editorCompany && (
                                  <Badge variant="secondary">
                                    {editorCenters.length} 个节点
                                  </Badge>
                                )}
                              </div>
                              <div className="max-h-80 overflow-y-auto">
                                <button
                                  type="button"
                                  data-testid="center-option-c-none"
                                  aria-pressed={search.centerDraft === "none"}
                                  onClick={() =>
                                    updateSearch({ centerDraft: "none" })
                                  }
                                  className={cn(
                                    "flex w-full items-center gap-3 border-b px-3 py-3 text-left hover:bg-muted/40",
                                    search.centerDraft === "none" &&
                                      "bg-primary/5",
                                  )}
                                >
                                  <span className="min-w-0 flex-1">
                                    <span className="block text-sm font-medium">
                                      未分配
                                    </span>
                                    <span className="mt-0.5 block text-xs text-muted-foreground">
                                      清除成本中心，不使用任何默认公司或节点
                                    </span>
                                  </span>
                                  {search.centerDraft === "none" && (
                                    <Check className="size-4 shrink-0 text-primary-text" />
                                  )}
                                </button>

                                {!search.editorCompany ? (
                                  <div className="px-4 py-12 text-center text-sm text-muted-foreground">
                                    请先在左侧选择成本中心所属公司
                                  </div>
                                ) : (
                                  editorCenters.map((center) => {
                                    const active =
                                      search.centerDraft === center.code
                                    return (
                                      <button
                                        type="button"
                                        key={center.code}
                                        data-testid={`center-option-c-${center.code}`}
                                        aria-pressed={active}
                                        onClick={() =>
                                          updateSearch({
                                            centerDraft: center.code,
                                          })
                                        }
                                        className={cn(
                                          "flex w-full items-start gap-2 border-b py-3 pr-3 text-left last:border-0 hover:bg-muted/40",
                                          active && "bg-primary/5",
                                        )}
                                        style={{
                                          paddingLeft: `${12 + (center.path.length - 1) * 18}px`,
                                        }}
                                      >
                                        <Network className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
                                        <span className="min-w-0 flex-1">
                                          <span className="flex flex-wrap items-center gap-2">
                                            <span className="text-sm font-medium">
                                              {center.name}
                                            </span>
                                            <code className="rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground">
                                              {center.code}
                                            </code>
                                          </span>
                                          <span className="mt-1 block text-xs leading-5 text-muted-foreground">
                                            {centerPathLabel(center)}
                                          </span>
                                        </span>
                                        {active && (
                                          <Check className="mt-0.5 size-4 shrink-0 text-primary-text" />
                                        )}
                                      </button>
                                    )
                                  })
                                )}
                              </div>
                            </section>

                            <section
                              className="rounded-lg border bg-background p-4 md:col-span-2 2xl:col-span-1"
                              data-testid="selection-preview-c"
                            >
                              <p className="text-xs font-semibold">
                                3 · 选择预览
                              </p>
                              <div className="mt-4">
                                <CostCenterLabel
                                  code={draftCenter?.code ?? null}
                                />
                              </div>
                              <div className="mt-4 border-t pt-3 text-xs leading-5 text-muted-foreground">
                                <p>员工：{selectedEmployee.name}</p>
                                <p className="mt-1">
                                  行政公司：{selectedEmployee.adminCompany}
                                </p>
                                <p className="mt-1">
                                  草稿：{search.centerDraft || "未选择"}
                                </p>
                              </div>
                            </section>
                          </div>

                          <div className="flex items-center justify-end gap-2 border-t bg-background px-5 py-4">
                            <Button variant="outline" onClick={closeEditor}>
                              取消
                            </Button>
                            <Button
                              onClick={saveAssignment}
                              data-testid="save-assignment-c"
                            >
                              <Save />
                              保存成本归属
                            </Button>
                          </div>
                        </div>
                      )}
                    </>
                  ) : (
                    <div className="flex min-h-72 flex-col items-center justify-center p-8 text-center">
                      <UsersRound className="size-8 text-muted-foreground" />
                      <p className="mt-3 text-sm font-medium">
                        暂无可显示的员工详情
                      </p>
                      <p className="mt-1 text-xs text-muted-foreground">
                        请调整上方的双维度范围。
                      </p>
                    </div>
                  )}
                </section>
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-6xl">
              <CapabilityPreview
                page={search.page}
                search={search}
                updateSearch={updateSearch}
              />
            </div>
          )}
        </main>
      </div>
    </div>
  )
}

export default VariantC
