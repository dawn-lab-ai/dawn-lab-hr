import {
  Building2,
  Check,
  Network,
  RotateCcw,
  Save,
  Search,
  X,
} from "lucide-react"
import { useEffect, useState } from "react"

import { Logo } from "@/components/Common/Logo"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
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

// Design B: a search-first workspace with top capability tabs and dual filter rail.
export function VariantB({
  search,
  employees,
  updateSearch,
  closeEditor,
  saveAssignment,
  openEmployeeEditor,
  openEmployeeDelete,
}: VariantProps) {
  const [query, setQuery] = useState("")
  const [companyFilter, setCompanyFilter] = useState("all")
  const visibleEmployees = filterEmployees(employees, search)
  const activeFilterCount = [
    search.employeeAdminCompany,
    search.employeeAdminDepartment,
    search.employeeCostCompany,
    search.employeeCostCenter,
    search.employeeCostStatus === "unassigned" ? "unassigned" : "",
  ].filter(Boolean).length
  const currentEmployee = getEmployee(employees, search.employeeId)
  const draftCenter = getCostCenter(search.centerDraft)

  useEffect(() => {
    if (search.editor) {
      setQuery("")
      setCompanyFilter("all")
    }
  }, [search.editor])

  const normalizedQuery = query.trim().toLowerCase()
  const matchingCenters = costCenters.filter((center) => {
    if (companyFilter !== "all" && center.company !== companyFilter)
      return false
    const searchableText = [
      center.company,
      center.name,
      center.path.join(" "),
      centerPathLabel(center),
      center.code,
    ]
      .join(" ")
      .toLowerCase()
    return searchableText.includes(normalizedQuery)
  })

  return (
    <div
      className="min-h-screen bg-muted/20 pb-44 text-foreground"
      data-testid="variant-b"
    >
      <header className="border-b bg-background">
        <div className="mx-auto flex h-16 max-w-[1500px] items-center justify-between px-4 md:px-6">
          <div className="flex items-center gap-4">
            <Logo asLink={false} />
            <span className="hidden h-5 w-px bg-border sm:block" />
            <span className="hidden text-sm font-medium sm:block">
              基础管理
            </span>
          </div>
          <div className="flex items-center gap-3">
            <HeaderCompanyFilters search={search} updateSearch={updateSearch} />
            <PrototypeMark />
            <EmployeeAvatar name="林岚" />
          </div>
        </div>
        <nav
          aria-label="基础管理导航"
          className="mx-auto flex max-w-[1500px] gap-1 overflow-x-auto px-3 md:px-5"
        >
          {capabilityItems.map((item) => {
            const active = item.key === search.page
            return (
              <button
                type="button"
                key={item.key}
                onClick={() => updateSearch({ page: item.key, editor: false })}
                className={cn(
                  "relative flex shrink-0 items-center gap-2 px-4 py-3 text-sm transition-colors",
                  active
                    ? "font-medium text-primary-text"
                    : "text-muted-foreground hover:text-foreground",
                )}
              >
                <item.icon className="size-4" />
                {item.label}
                {active && (
                  <span className="absolute inset-x-3 bottom-0 h-0.5 rounded-full bg-primary" />
                )}
              </button>
            )
          })}
        </nav>
      </header>

      <main className="mx-auto max-w-[1500px] p-4 md:p-6 lg:p-8">
        {search.page !== "employees" ? (
          <div className="rounded-xl border bg-background p-5 md:p-6">
            <CapabilityPreview
              page={search.page}
              search={search}
              updateSearch={updateSearch}
            />
          </div>
        ) : (
          <div className="space-y-5">
            <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-primary-text">
                  Employee workspace
                </p>
                <h1 className="mt-1 text-2xl font-bold tracking-tight">
                  员工工作区
                </h1>
              </div>
              <div className="flex items-center gap-3">
                <p className="text-sm text-muted-foreground">
                  左侧维度筛选 · 右侧结果 · 搜索式成本归属
                </p>
                <NewEmployeeButton
                  onClick={() => openEmployeeEditor("create")}
                />
              </div>
            </div>

            <div className="grid overflow-hidden rounded-xl border bg-background shadow-xs lg:grid-cols-[250px_minmax(0,1fr)]">
              <aside className="border-b bg-muted/20 p-4 lg:border-b-0 lg:border-r">
                <div className="mb-5 flex items-center justify-between">
                  <h2 className="text-sm font-semibold">筛选维度</h2>
                  <Button
                    variant="ghost"
                    size="sm"
                    data-testid="clear-employee-filters-b"
                    aria-label="清除员工筛选"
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
                    <RotateCcw />
                    清除
                  </Button>
                </div>
                <div className="space-y-5">
                  <section data-testid="admin-filter-b">
                    <div className="mb-3 flex items-center gap-2">
                      <Building2 className="size-4 text-primary-text" />
                      <h3 className="text-xs font-semibold uppercase tracking-wider">
                        行政归属
                      </h3>
                    </div>
                    <AdminDepartmentSelect
                      company={search.employeeAdminCompany}
                      value={search.employeeAdminDepartment}
                      onChange={(value) =>
                        updateSearch({ employeeAdminDepartment: value })
                      }
                    />
                    <p className="mt-2 text-xs leading-5 text-muted-foreground">
                      选择行政部门；行政公司由 Header 右侧统一维护。
                    </p>
                  </section>
                  <div className="h-px bg-border" />
                  <section data-testid="cost-filter-b">
                    <div className="mb-3 flex items-center gap-2">
                      <Network className="size-4 text-amber-600 dark:text-amber-400" />
                      <h3 className="text-xs font-semibold uppercase tracking-wider">
                        成本归属
                      </h3>
                    </div>
                    <CostCenterFilterSelect
                      company={search.employeeCostCompany}
                      value={search.employeeCostCenter}
                      disabled={search.employeeCostStatus === "unassigned"}
                      onChange={(value) =>
                        updateSearch({ employeeCostCenter: value })
                      }
                    />
                    <div className="mt-3 grid grid-cols-2 rounded-md border bg-background p-1">
                      {(["all", "unassigned"] as const).map((status) => (
                        <button
                          type="button"
                          key={status}
                          data-testid={`employee-cost-status-b-${status}`}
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
                            "rounded px-2 py-1.5 text-xs",
                            search.employeeCostStatus === status
                              ? "bg-secondary font-medium shadow-xs"
                              : "text-muted-foreground",
                          )}
                        >
                          {status === "all" ? "全部" : "仅未分配"}
                        </button>
                      ))}
                    </div>
                    <p className="mt-2 text-xs leading-5 text-muted-foreground">
                      与行政归属条件按 AND 组合；未分配时清空具体中心。
                    </p>
                  </section>
                </div>
                <div className="mt-6 rounded-lg border bg-background p-3 text-xs leading-5 text-muted-foreground">
                  每个页面只读取自己的 URL 参数；顶部页签不会复制公司筛选。
                </div>
              </aside>

              <section className="min-w-0">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-3">
                  <div
                    className="flex flex-wrap items-center gap-2 text-xs"
                    data-testid="active-filters-b"
                  >
                    <span className="mr-1 text-muted-foreground">
                      {activeFilterCount > 0
                        ? `已启用 ${activeFilterCount} 项筛选`
                        : "未启用筛选"}
                    </span>
                    <Badge variant="outline">
                      行政：{search.employeeAdminCompany || "全部"} /
                      {search.employeeAdminDepartment.split("/").pop() ||
                        "全部部门"}
                    </Badge>
                    <span className="text-muted-foreground">且</span>
                    <Badge variant="outline">
                      成本：{search.employeeCostCompany || "全部"} /
                      {search.employeeCostCenter || "全部成本中心"}
                    </Badge>
                    {search.employeeCostStatus === "unassigned" && (
                      <Badge variant="secondary">仅未分配</Badge>
                    )}
                  </div>
                  <span
                    className="text-xs text-muted-foreground"
                    data-testid="employee-count-b"
                  >
                    找到{" "}
                    <strong className="text-foreground">
                      {visibleEmployees.length}
                    </strong>{" "}
                    / {employees.length} 人
                  </span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[920px] text-left text-sm">
                    <thead className="bg-muted/30 text-xs text-muted-foreground">
                      <tr>
                        <th className="px-4 py-3 font-medium">工号</th>
                        <th className="px-4 py-3 font-medium">姓名</th>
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
                          data-testid={`employee-b-${employee.id}`}
                          data-employee-id={employee.id}
                        >
                          <td className="px-4 py-3">
                            <code className="text-xs text-muted-foreground">
                              {employee.id}
                            </code>
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-2.5">
                              <EmployeeAvatar name={employee.name} />
                              <span className="font-medium">
                                {employee.name}
                              </span>
                            </div>
                          </td>
                          <td className="px-4 py-3">
                            <p>{employee.adminCompany}</p>
                            <p className="mt-1 text-xs text-muted-foreground">
                              {employee.department} · {employee.position}
                            </p>
                          </td>
                          <td className="max-w-64 px-4 py-3">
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
                    <div className="border-t py-20 text-center text-sm text-muted-foreground">
                      当前双维度条件下没有员工
                    </div>
                  )}
                </div>
              </section>
            </div>
          </div>
        )}
      </main>

      {search.editor && currentEmployee && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4"
          data-testid="editor-b"
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="editor-b-title"
            className="flex max-h-[86vh] w-full max-w-3xl flex-col overflow-hidden rounded-xl border bg-background shadow-2xl"
          >
            <div className="flex items-start justify-between border-b p-5">
              <div>
                <Badge variant="outline">搜索优先</Badge>
                <h2 id="editor-b-title" className="mt-2 text-xl font-semibold">
                  为 {currentEmployee.name} 选择成本中心
                </h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  行政公司 {currentEmployee.adminCompany} 不参与搜索范围限制
                </p>
              </div>
              <Button
                variant="ghost"
                size="icon"
                aria-label="关闭成本归属维护"
                data-testid="close-editor-b"
                onClick={closeEditor}
              >
                <X />
              </Button>
            </div>

            <div className="space-y-4 overflow-y-auto p-5">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  autoFocus
                  aria-label="搜索全部公司的成本中心"
                  data-testid="editor-search-b"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="搜索公司、层级路径、名称或成本中心编码，例如“一部”"
                  className="h-11 pl-9"
                />
              </div>
              <div className="flex gap-2 overflow-x-auto pb-1">
                {[{ code: "all", name: "全部公司" }, ...companies].map(
                  (company) => (
                    <button
                      type="button"
                      key={company.code}
                      data-testid={`editor-company-b-${company.code}`}
                      aria-pressed={
                        companyFilter ===
                        (company.code === "all" ? "all" : company.name)
                      }
                      onClick={() =>
                        setCompanyFilter(
                          company.code === "all" ? "all" : company.name,
                        )
                      }
                      className={cn(
                        "shrink-0 rounded-full border px-3 py-1.5 text-xs transition-colors",
                        companyFilter ===
                          (company.code === "all" ? "all" : company.name)
                          ? "border-primary bg-primary/10 font-medium text-primary-text"
                          : "text-muted-foreground hover:text-foreground",
                      )}
                    >
                      {company.name}
                    </button>
                  ),
                )}
              </div>
              <button
                type="button"
                data-testid="center-option-b-none"
                aria-pressed={search.centerDraft === "none"}
                onClick={() => updateSearch({ centerDraft: "none" })}
                className={cn(
                  "flex w-full items-center justify-between rounded-lg border p-3 text-left",
                  search.centerDraft === "none" &&
                    "border-primary bg-primary/5",
                )}
              >
                <span>
                  <span className="block text-sm font-medium">未分配</span>
                  <span className="text-xs text-muted-foreground">
                    清除当前成本中心
                  </span>
                </span>
                {search.centerDraft === "none" && (
                  <Check className="size-4 text-primary-text" />
                )}
              </button>

              <div className="space-y-4">
                {companies.map((company) => {
                  const companyCenters = matchingCenters.filter(
                    (center) => center.company === company.name,
                  )
                  if (companyCenters.length === 0) return null
                  return (
                    <section key={company.code}>
                      <h3 className="mb-2 flex items-center gap-2 text-xs font-semibold text-muted-foreground">
                        <Building2 className="size-3.5" />
                        {company.name}
                        <span>·</span>
                        <span>{companyCenters.length} 个结果</span>
                      </h3>
                      <div className="overflow-hidden rounded-lg border">
                        {companyCenters.map((center) => {
                          const selected = search.centerDraft === center.code
                          return (
                            <button
                              type="button"
                              key={center.code}
                              data-testid={`center-option-b-${center.code}`}
                              aria-pressed={selected}
                              onClick={() =>
                                updateSearch({ centerDraft: center.code })
                              }
                              className={cn(
                                "flex w-full items-center gap-3 border-b px-4 py-3 text-left last:border-0 hover:bg-muted/40",
                                selected &&
                                  "bg-primary/5 ring-1 ring-inset ring-primary/30",
                              )}
                            >
                              <Network className="size-4 shrink-0 text-muted-foreground" />
                              <span className="min-w-0 flex-1">
                                <span className="flex flex-wrap items-center gap-2">
                                  <span className="text-sm font-medium">
                                    {center.name}
                                  </span>
                                  <code className="rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground">
                                    {center.code}
                                  </code>
                                </span>
                                <span className="mt-1 block text-xs text-muted-foreground">
                                  {centerPathLabel(center)}
                                </span>
                              </span>
                              {selected && (
                                <Check className="size-4 shrink-0 text-primary-text" />
                              )}
                            </button>
                          )
                        })}
                      </div>
                    </section>
                  )
                })}
                {matchingCenters.length === 0 && (
                  <div className="rounded-lg border border-dashed py-10 text-center text-sm text-muted-foreground">
                    没有匹配的成本中心
                  </div>
                )}
              </div>
            </div>

            <div className="flex flex-col justify-between gap-3 border-t bg-muted/20 p-4 sm:flex-row sm:items-center">
              <div className="min-w-0" data-testid="selection-preview-b">
                <p className="mb-1 text-xs text-muted-foreground">
                  已选成本归属 · 完整路径
                </p>
                {draftCenter ? (
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-medium">
                      {centerPathLabel(draftCenter)}
                    </p>
                    <code className="rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground">
                      {draftCenter.code}
                    </code>
                  </div>
                ) : (
                  <p className="text-sm font-medium">
                    未分配
                    <span className="ml-2 text-xs font-normal text-muted-foreground">
                      不关联任何成本中心
                    </span>
                  </p>
                )}
              </div>
              <div className="flex shrink-0 justify-end gap-2">
                <Button
                  variant="outline"
                  data-testid="cancel-assignment-b"
                  onClick={closeEditor}
                >
                  取消
                </Button>
                <Button
                  data-testid="save-assignment-b"
                  onClick={saveAssignment}
                >
                  <Save />
                  保存
                </Button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default VariantB
