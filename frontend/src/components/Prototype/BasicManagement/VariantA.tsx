import {
  Building2,
  Check,
  ChevronRight,
  Network,
  Save,
  SlidersHorizontal,
  X,
} from "lucide-react"

import { Logo } from "@/components/Common/Logo"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import {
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
  CompanySelect,
  CostCenterFilterSelect,
  CostCenterLabel,
  capabilityItems,
  EmployeeAvatar,
  EmployeeStatusBadge,
  FilterNote,
  HeaderCompanyFilters,
  PrototypeMark,
} from "./shared"

// Three variants of basic management, switchable via ?variant=, on /prototype/basic-management.
function VariantA({
  search,
  employees,
  updateSearch,
  closeEditor,
  saveAssignment,
  openEmployeeEditor,
  openEmployeeDelete,
}: VariantProps) {
  const visibleEmployees = filterEmployees(employees, search)
  const currentEmployee = getEmployee(employees, search.employeeId)
  const draftCenter = getCostCenter(search.centerDraft)
  const editorCenters = costCenters.filter(
    (center) => center.company === search.editorCompany,
  )

  const navigation = (mobile = false) => (
    <nav
      aria-label="基础管理导航"
      className={cn(
        mobile
          ? "flex gap-2 overflow-x-auto border-b bg-background px-4 py-3 lg:hidden"
          : "space-y-1",
      )}
    >
      {capabilityItems.map((item) => {
        const active = search.page === item.key
        return (
          <button
            type="button"
            key={item.key}
            onClick={() => updateSearch({ page: item.key, editor: false })}
            className={cn(
              "flex items-center gap-3 rounded-md text-left text-sm transition-colors",
              mobile ? "shrink-0 px-3 py-2" : "w-full px-3 py-2.5",
              active
                ? "bg-sidebar-accent font-medium text-sidebar-primary"
                : "text-muted-foreground hover:bg-sidebar-accent/70 hover:text-foreground",
            )}
          >
            <item.icon className="size-4 shrink-0" />
            <span>{item.label}</span>
            {!mobile && active && <ChevronRight className="ml-auto size-4" />}
          </button>
        )
      })}
    </nav>
  )

  return (
    <div
      className="min-h-screen bg-background pb-44 text-foreground"
      data-testid="variant-a"
    >
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r bg-sidebar lg:flex">
        <div className="flex h-20 items-center border-b px-6">
          <Logo asLink={false} />
        </div>
        <div className="px-4 pb-3 pt-5">
          <p className="px-3 text-xs font-medium uppercase tracking-wider text-muted-foreground">
            基础管理
          </p>
          <p className="px-3 pb-3 pt-1 text-xs text-muted-foreground">
            晨星集团 · 四项业务能力
          </p>
          {navigation()}
        </div>
        <div className="mt-auto p-4">
          <div className="rounded-lg border bg-background/60 p-3">
            <p className="text-xs font-medium">独立公司上下文</p>
            <p className="mt-1 text-xs leading-5 text-muted-foreground">
              切换入口不复制来源页筛选，各页面只读取自己的 URL 参数。
            </p>
          </div>
        </div>
      </aside>

      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b bg-background/95 px-4 backdrop-blur md:px-6">
          <div className="flex items-center gap-2 text-sm">
            <span className="text-muted-foreground">基础管理</span>
            <ChevronRight className="size-4 text-muted-foreground" />
            <span className="font-medium">
              {capabilityItems.find((item) => item.key === search.page)?.label}
            </span>
          </div>
          <div className="flex items-center gap-3">
            <HeaderCompanyFilters search={search} updateSearch={updateSearch} />
            <PrototypeMark className="hidden sm:inline-flex" />
            <Badge variant="secondary">晨星集团</Badge>
            <EmployeeAvatar name="林岚" />
          </div>
        </header>
        {navigation(true)}

        <main className="mx-auto max-w-[1500px] p-4 md:p-6 lg:p-8">
          {search.page === "employees" ? (
            <div className="space-y-5">
              <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                <div>
                  <h1 className="text-2xl font-bold tracking-tight">员工</h1>
                  <p className="mt-1 text-sm text-muted-foreground">
                    行政归属与成本归属分别筛选，互不改写。
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <NewEmployeeButton
                    onClick={() => openEmployeeEditor("create")}
                  />
                  <Badge variant="outline" className="w-fit gap-1.5">
                    <SlidersHorizontal />
                    查询状态保存在 URL
                  </Badge>
                </div>
              </div>

              <section className="rounded-lg border bg-card p-4 shadow-xs">
                <div className="grid gap-4 xl:grid-cols-2">
                  <div className="rounded-md border border-primary/20 bg-primary/[0.035] p-4">
                    <div className="mb-3 flex items-center gap-2">
                      <Building2 className="size-4 text-primary-text" />
                      <h2 className="text-sm font-semibold">行政归属</h2>
                    </div>
                    <AdminDepartmentSelect
                      company={search.employeeAdminCompany}
                      value={search.employeeAdminDepartment}
                      onChange={(value) =>
                        updateSearch({ employeeAdminDepartment: value })
                      }
                    />
                    <div className="mt-2">
                      <FilterNote>
                        按员工当前行政部门过滤；行政公司在 Header 右侧选择。
                      </FilterNote>
                    </div>
                  </div>
                  <div className="rounded-md border border-amber-500/20 bg-amber-500/[0.035] p-4">
                    <div className="mb-3 flex items-center gap-2">
                      <Network className="size-4 text-amber-600 dark:text-amber-400" />
                      <h2 className="text-sm font-semibold">成本归属</h2>
                    </div>
                    <div className="grid gap-3 sm:grid-cols-[1fr_auto] sm:items-end">
                      <CostCenterFilterSelect
                        company={search.employeeCostCompany}
                        value={search.employeeCostCenter}
                        disabled={search.employeeCostStatus === "unassigned"}
                        onChange={(value) =>
                          updateSearch({ employeeCostCenter: value })
                        }
                      />
                      <div className="flex h-9 rounded-md border bg-background p-1">
                        {(["all", "unassigned"] as const).map((status) => (
                          <button
                            type="button"
                            key={status}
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
                              "rounded px-3 text-xs transition-colors",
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
                    <div className="mt-2">
                      <FilterNote>
                        可选择任意层级成本中心；仅未分配时会清空具体中心选择。
                      </FilterNote>
                    </div>
                  </div>
                </div>
                <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t pt-3 text-xs text-muted-foreground">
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
                    重置员工筛选
                  </Button>
                </div>
              </section>

              <section className="overflow-hidden rounded-lg border bg-card">
                <div className="flex items-center justify-between border-b px-4 py-3">
                  <h2 className="text-sm font-medium">员工列表</h2>
                  <span className="text-xs text-muted-foreground">
                    {visibleEmployees.length} / {employees.length} 人
                  </span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[880px] text-left text-sm">
                    <thead className="bg-muted/40 text-xs text-muted-foreground">
                      <tr>
                        <th className="px-4 py-3 font-medium">员工</th>
                        <th className="px-4 py-3 font-medium">行政归属</th>
                        <th className="px-4 py-3 font-medium">成本归属</th>
                        <th className="px-4 py-3 font-medium">状态</th>
                        <th className="px-4 py-3 text-right font-medium">
                          操作
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {visibleEmployees.map((employee) => (
                        <tr
                          key={employee.id}
                          className="border-t transition-colors hover:bg-muted/20"
                          data-testid={`employee-a-${employee.id}`}
                        >
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-3">
                              <EmployeeAvatar name={employee.name} />
                              <div>
                                <p className="font-medium">{employee.name}</p>
                                <p className="text-xs text-muted-foreground">
                                  {employee.id}
                                </p>
                              </div>
                            </div>
                          </td>
                          <td className="px-4 py-3">
                            <p>{employee.adminCompany}</p>
                            <p className="mt-0.5 text-xs text-muted-foreground">
                              {employee.department} · {employee.position}
                            </p>
                          </td>
                          <td className="max-w-72 px-4 py-3">
                            <CostCenterLabel
                              code={employee.costCenterCode}
                              compact
                            />
                          </td>
                          <td className="px-4 py-3">
                            <EmployeeStatusBadge status={employee.status} />
                          </td>
                          <td className="px-4 py-3 text-right">
                            <div className="inline-flex items-center gap-2">
                              <EmployeeCrudActions
                                employee={employee}
                                onEdit={() =>
                                  openEmployeeEditor("edit", employee.id)
                                }
                                onDelete={() => openEmployeeDelete(employee.id)}
                              />
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {visibleEmployees.length === 0 && (
                    <div className="border-t py-16 text-center text-sm text-muted-foreground">
                      没有符合当前双维度条件的员工
                    </div>
                  )}
                </div>
              </section>
            </div>
          ) : (
            <CapabilityPreview
              page={search.page}
              search={search}
              updateSearch={updateSearch}
            />
          )}
        </main>
      </div>

      {search.editor && currentEmployee && (
        <div className="fixed inset-0 z-50 bg-black/50" data-testid="editor-a">
          <button
            type="button"
            aria-label="关闭成本归属维护"
            className="absolute inset-0 h-full w-full cursor-default"
            onClick={closeEditor}
          />
          <aside className="absolute inset-y-0 right-0 flex w-full max-w-xl flex-col overflow-y-auto border-l bg-background shadow-2xl">
            <div className="flex items-start justify-between border-b p-6">
              <div>
                <p className="text-xs font-medium text-primary-text">
                  员工成本归属
                </p>
                <h2 className="mt-1 text-xl font-semibold">
                  {currentEmployee.name} · {currentEmployee.id}
                </h2>
                <p className="mt-2 text-sm text-muted-foreground">
                  行政公司：{currentEmployee.adminCompany}（不限制成本公司）
                </p>
              </div>
              <Button variant="ghost" size="icon" onClick={closeEditor}>
                <X />
                <span className="sr-only">关闭</span>
              </Button>
            </div>

            <div className="flex-1 space-y-6 p-6">
              <div className="rounded-lg border border-primary/20 bg-primary/[0.035] p-4">
                <p className="text-sm font-medium">两阶段选择</p>
                <p className="mt-1 text-xs leading-5 text-muted-foreground">
                  先选成本中心所属公司，再选该公司内任意层级的成本中心。初始不按行政公司预筛。
                </p>
              </div>
              <CompanySelect
                label="第一步 · 成本中心所属公司"
                value={search.editorCompany}
                allowAll={false}
                onChange={(value) =>
                  updateSearch({ editorCompany: value, centerDraft: "none" })
                }
              />

              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-medium">第二步 · 成本中心</p>
                  {search.editorCompany && (
                    <Badge variant="secondary">
                      {editorCenters.length} 个可选节点
                    </Badge>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => updateSearch({ centerDraft: "none" })}
                  className={cn(
                    "flex w-full items-center justify-between rounded-lg border p-4 text-left",
                    search.centerDraft === "none" &&
                      "border-primary bg-primary/5",
                  )}
                >
                  <span>
                    <span className="block text-sm font-medium">未分配</span>
                    <span className="mt-1 block text-xs text-muted-foreground">
                      清除当前成本中心，不代表零成本或默认中心
                    </span>
                  </span>
                  {search.centerDraft === "none" && (
                    <Check className="size-4 text-primary-text" />
                  )}
                </button>

                {!search.editorCompany ? (
                  <div className="rounded-lg border border-dashed py-12 text-center text-sm text-muted-foreground">
                    请先选择成本中心所属公司
                  </div>
                ) : (
                  <div className="overflow-hidden rounded-lg border">
                    {editorCenters.map((center) => {
                      const selected = search.centerDraft === center.code
                      return (
                        <button
                          type="button"
                          key={center.code}
                          onClick={() =>
                            updateSearch({ centerDraft: center.code })
                          }
                          className={cn(
                            "flex w-full items-center gap-3 border-b px-4 py-3 text-left last:border-0 hover:bg-muted/40",
                            selected && "bg-primary/5",
                          )}
                          style={{
                            paddingLeft: `${16 + (center.path.length - 1) * 22}px`,
                          }}
                        >
                          <Network className="size-4 shrink-0 text-muted-foreground" />
                          <span className="min-w-0 flex-1">
                            <span className="flex flex-wrap items-center gap-2">
                              <span className="text-sm font-medium">
                                {center.name}
                              </span>
                              <code className="text-xs text-muted-foreground">
                                {center.code}
                              </code>
                            </span>
                            <span className="mt-0.5 block truncate text-xs text-muted-foreground">
                              {center.company} / {center.path.join(" / ")}
                            </span>
                          </span>
                          {selected && (
                            <Check className="size-4 shrink-0 text-primary-text" />
                          )}
                        </button>
                      )
                    })}
                  </div>
                )}
              </div>

              <div className="rounded-lg border bg-muted/20 p-4">
                <p className="mb-2 text-xs font-medium text-muted-foreground">
                  当前选择预览
                </p>
                <CostCenterLabel code={draftCenter?.code ?? null} />
              </div>
            </div>

            <div className="sticky bottom-0 flex items-center justify-end gap-2 border-t bg-background p-4 pr-56">
              <Button variant="outline" onClick={closeEditor}>
                取消
              </Button>
              <Button onClick={saveAssignment}>
                <Save />
                保存成本归属
              </Button>
            </div>
          </aside>
        </div>
      )}
    </div>
  )
}

export default VariantA
