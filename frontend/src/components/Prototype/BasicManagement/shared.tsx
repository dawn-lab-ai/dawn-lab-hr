import {
  BriefcaseBusiness,
  Building2,
  FlaskConical,
  Network,
  UsersRound,
} from "lucide-react"
import type { ReactNode } from "react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import {
  type Capability,
  companies,
  costCenters,
  departments,
  type Employee,
  getCostCenter,
  type PrototypeSearch,
  type UpdateSearch,
  type VariantKey,
} from "./data"
import { PositionWorkspace } from "./PositionWorkspace"
import { TreeWorkspace } from "./TreeWorkspace"

export const capabilityItems: Array<{
  key: Capability
  label: string
  description: string
  icon: typeof Building2
}> = [
  {
    key: "organization",
    label: "行政组织",
    description: "公司与部门",
    icon: Building2,
  },
  {
    key: "positions",
    label: "职位",
    description: "公司职位档案",
    icon: BriefcaseBusiness,
  },
  {
    key: "employees",
    label: "员工",
    description: "行政与成本归属",
    icon: UsersRound,
  },
  {
    key: "cost-centers",
    label: "成本中心",
    description: "独立成本维度",
    icon: Network,
  },
]

export const variantNames: Record<VariantKey, string> = {
  A: "经典侧边栏",
  B: "搜索优先工作区",
  C: "双维度主从台",
}

export function PrototypeMark({ className }: { className?: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(
        "border-primary/30 bg-primary/10 text-primary-text gap-1.5",
        className,
      )}
    >
      <FlaskConical />
      交互原型 · 非生产页面
    </Badge>
  )
}

export function CompanySelect({
  label,
  value,
  onChange,
  allowAll = true,
  className,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  allowAll?: boolean
  className?: string
}) {
  return (
    <label className={cn("block space-y-1.5", className)}>
      <span className="text-xs font-medium text-muted-foreground">{label}</span>
      <select
        aria-label={label}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="border-input bg-background text-foreground focus-visible:border-ring focus-visible:ring-ring/50 h-9 w-full rounded-md border px-3 text-sm shadow-xs outline-none focus-visible:ring-[3px]"
      >
        {allowAll && <option value="">全部公司</option>}
        {!allowAll && <option value="">请选择公司</option>}
        {companies.map((company) => (
          <option key={company.code} value={company.name}>
            {company.name} · {company.code}
          </option>
        ))}
      </select>
    </label>
  )
}

function HeaderSelect({
  label,
  value,
  onChange,
}: {
  label: string
  value: string
  onChange: (value: string) => void
}) {
  return (
    <label className="flex items-center gap-2">
      <span className="hidden text-xs text-muted-foreground xl:inline">
        {label}
      </span>
      <select
        aria-label={label}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="border-input bg-background text-foreground focus-visible:border-ring focus-visible:ring-ring/50 h-9 w-36 rounded-md border px-2 text-xs shadow-xs outline-none focus-visible:ring-[3px]"
      >
        <option value="">全部公司</option>
        {companies.map((company) => (
          <option key={company.code} value={company.name}>
            {company.name}
          </option>
        ))}
      </select>
    </label>
  )
}

export function HeaderCompanyFilters({
  search,
  updateSearch,
  className,
}: {
  search: PrototypeSearch
  updateSearch: UpdateSearch
  className?: string
}) {
  if (search.page === "employees") {
    return (
      <div
        className={cn("hidden items-center gap-2 md:flex", className)}
        data-testid="header-company-filters"
      >
        <HeaderSelect
          label="行政公司"
          value={search.employeeAdminCompany}
          onChange={(value) =>
            updateSearch({
              employeeAdminCompany: value,
              employeeAdminDepartment: "",
            })
          }
        />
        <HeaderSelect
          label="成本中心所属公司"
          value={search.employeeCostCompany}
          onChange={(value) =>
            updateSearch({
              employeeCostCompany: value,
              employeeCostCenter: "",
            })
          }
        />
      </div>
    )
  }

  const field =
    search.page === "organization"
      ? "orgCompany"
      : search.page === "positions"
        ? "positionCompany"
        : "costCenterCompany"
  return (
    <div
      className={cn("hidden items-center gap-2 md:flex", className)}
      data-testid="header-company-filters"
    >
      <HeaderSelect
        label="本页公司筛选"
        value={search[field]}
        onChange={(value) => updateSearch({ [field]: value })}
      />
    </div>
  )
}

export function AdminDepartmentSelect({
  value,
  company,
  onChange,
  className,
}: {
  value: string
  company: string
  onChange: (value: string) => void
  className?: string
}) {
  const options = departments
    .filter((department) => !company || department.company === company)
    .flatMap((department) => [
      {
        value: `${department.company}/${department.name}`,
        label: `${department.company} / ${department.name}`,
      },
      ...department.children.map((child) => ({
        value: `${department.company}/${department.name}/${child}`,
        label: `${department.company} / ${department.name} / ${child}`,
      })),
    ])

  return (
    <label className={cn("block space-y-1.5", className)}>
      <span className="text-xs font-medium text-muted-foreground">
        行政部门
      </span>
      <select
        aria-label="行政部门"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="border-input bg-background text-foreground focus-visible:border-ring focus-visible:ring-ring/50 h-9 w-full rounded-md border px-3 text-sm shadow-xs outline-none focus-visible:ring-[3px]"
      >
        <option value="">全部部门</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  )
}

export function CostCenterFilterSelect({
  value,
  company,
  onChange,
  disabled = false,
  className,
}: {
  value: string
  company: string
  onChange: (value: string) => void
  disabled?: boolean
  className?: string
}) {
  const options = costCenters.filter(
    (center) => !company || center.company === company,
  )
  return (
    <label className={cn("block space-y-1.5", className)}>
      <span className="text-xs font-medium text-muted-foreground">
        成本中心
      </span>
      <select
        aria-label="成本中心筛选"
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        className="border-input bg-background text-foreground focus-visible:border-ring focus-visible:ring-ring/50 h-9 w-full rounded-md border px-3 text-sm shadow-xs outline-none focus-visible:ring-[3px] disabled:cursor-not-allowed disabled:opacity-50"
      >
        <option value="">全部成本中心</option>
        {options.map((center) => (
          <option key={center.code} value={center.code}>
            {center.company} / {center.path.join(" / ")} · {center.code}
          </option>
        ))}
      </select>
    </label>
  )
}

export function EmployeeStatusBadge({
  status,
}: {
  status: Employee["status"]
}) {
  return (
    <Badge
      variant={status === "离职" ? "secondary" : "outline"}
      className={cn(
        status === "在职" &&
          "border-emerald-500/30 text-emerald-600 dark:text-emerald-400",
        status === "试用期" &&
          "border-amber-500/30 text-amber-600 dark:text-amber-400",
      )}
    >
      {status}
    </Badge>
  )
}

export function CostCenterLabel({
  code,
  compact = false,
}: {
  code: string | null
  compact?: boolean
}) {
  const center = getCostCenter(code)
  if (!center) {
    return (
      <div className="space-y-0.5">
        <Badge variant="secondary">未分配</Badge>
        {!compact && (
          <p className="text-xs text-muted-foreground">不推导默认成本中心</p>
        )}
      </div>
    )
  }
  return (
    <div className="min-w-0 space-y-0.5">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="font-medium">{center.name}</span>
        <code className="rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground">
          {center.code}
        </code>
      </div>
      <p className={cn("text-xs text-muted-foreground", compact && "truncate")}>
        {center.company} / {center.path.join(" / ")}
      </p>
    </div>
  )
}

export function EmployeeAvatar({
  name,
  className,
}: {
  name: string
  className?: string
}) {
  return (
    <span
      className={cn(
        "inline-flex size-8 shrink-0 items-center justify-center rounded-full bg-primary/10 text-xs font-semibold text-primary-text",
        className,
      )}
    >
      {name.slice(0, 1)}
    </span>
  )
}

export function FilterNote({ children }: { children: ReactNode }) {
  return (
    <p className="flex items-start gap-1.5 text-xs leading-5 text-muted-foreground">
      <span className="mt-2 size-1 shrink-0 rounded-full bg-primary" />
      <span>{children}</span>
    </p>
  )
}

const previewConfig = {
  organization: {
    title: "行政组织",
    description: "公司与部门共用行政组织上下文。",
    field: "orgCompany",
  },
  positions: {
    title: "职位",
    description: "职位使用自己的公司筛选，不继承行政组织页面。",
    field: "positionCompany",
  },
  "cost-centers": {
    title: "成本中心",
    description: "成本中心公司筛选与行政组织完全独立。",
    field: "costCenterCompany",
  },
} as const

export function CapabilityPreview({
  page,
  search,
  updateSearch,
}: {
  page: Exclude<Capability, "employees">
  search: PrototypeSearch
  updateSearch: UpdateSearch
}) {
  const config = previewConfig[page]
  const company = search[config.field]

  return (
    <section className="space-y-5" data-testid={`${page}-preview`}>
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{config.title}</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {config.description}
          </p>
        </div>
      </div>
      <div className="flex items-center justify-between rounded-lg border bg-muted/20 px-4 py-3 text-xs text-muted-foreground">
        <span>当前范围：{company || "全部公司"}</span>
        {company && (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => updateSearch({ [config.field]: "" })}
          >
            清空本页筛选
          </Button>
        )}
      </div>
      {page === "positions" && <PositionWorkspace company={company} />}
      {page !== "positions" && (
        <TreeWorkspace key={page} page={page} company={company} />
      )}
    </section>
  )
}
