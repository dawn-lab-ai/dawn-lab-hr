import { useQuery } from "@tanstack/react-query"
import { useNavigate, useRouterState } from "@tanstack/react-router"
import { ChevronRight, X } from "lucide-react"
import { Fragment } from "react"
import { useTranslation } from "react-i18next"

import { getCompaniesQueryOptions } from "@/components/Administrative/companyQueries"
import { getDepartmentsQueryOptions } from "@/components/Administrative/departmentQueries"
import { Logo } from "@/components/Common/Logo"
import { getCostCenterPath } from "@/components/CostCenters/costCenterPaths"
import { getCostCentersQueryOptions } from "@/components/CostCenters/costCenterQueries"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"

const NO_COMPANY = "__no_company__"

const breadcrumbs = [
  { prefix: "/administrative", keys: ["foundation", "administrative"] },
  { prefix: "/positions", keys: ["foundation", "positions"] },
  { prefix: "/employees", keys: ["foundation", "employees"] },
  { prefix: "/cost-centers", keys: ["foundation", "costCenters"] },
  { prefix: "/admin", keys: ["admin"] },
  { prefix: "/settings", keys: ["settings"] },
  { prefix: "/", keys: ["dashboard"] },
] as const

function CompanySelector({
  companyId,
  route,
}: {
  companyId?: string
  route: "/administrative" | "/positions" | "/cost-centers"
}) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { data: companies, isPending } = useQuery({
    ...getCompaniesQueryOptions(),
    enabled: true,
  })
  const selectedCompany = companies?.data.find(
    (company) => company.id === companyId,
  )

  const selectCompany = (value?: string) => {
    void navigate({
      to: route,
      search: (current) => ({ ...current, company: value }),
    })
  }

  return (
    <div className="flex min-w-0 items-center gap-2">
      <Select
        value={companyId ?? NO_COMPANY}
        onValueChange={(value) =>
          selectCompany(value === NO_COMPANY ? undefined : value)
        }
        disabled={isPending}
      >
        <SelectTrigger
          className="max-w-64 min-w-40"
          aria-label={t("administrative.companySelector.label")}
          data-testid="company-selector"
        >
          <SelectValue
            placeholder={t("administrative.companySelector.placeholder")}
          />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={NO_COMPANY}>
            {t("administrative.companySelector.none")}
          </SelectItem>
          {companies?.data.map((company) => (
            <SelectItem key={company.id} value={company.id}>
              {company.code} · {company.name}
            </SelectItem>
          ))}
          {companyId && !selectedCompany && !isPending && (
            <SelectItem value={companyId}>
              {t("administrative.companySelector.unavailable", {
                id: companyId,
              })}
            </SelectItem>
          )}
        </SelectContent>
      </Select>
      {selectedCompany && (
        <Badge
          variant={selectedCompany.is_active ? "default" : "secondary"}
          data-testid="header-company-status"
        >
          {selectedCompany.is_active
            ? t("administrative.active")
            : t("administrative.inactive")}
        </Badge>
      )}
      {companyId && (
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={t("administrative.companySelector.reset")}
          title={t("administrative.companySelector.reset")}
          data-testid="reset-company-filter"
          onClick={() => selectCompany()}
        >
          <X />
        </Button>
      )}
    </div>
  )
}

function EmployeeFilterContext({
  administrativeCompanyId,
  costCompanyId,
  departmentId,
  departmentScope = "subtree",
  costCenterId,
  costCenterScope = "subtree",
}: {
  administrativeCompanyId?: string
  costCompanyId?: string
  departmentId?: string
  departmentScope?: "subtree" | "current"
  costCenterId?: string
  costCenterScope?: "subtree" | "current"
}) {
  const { t } = useTranslation()
  const { data: companies } = useQuery(getCompaniesQueryOptions())
  const { data: departments } = useQuery({
    ...getDepartmentsQueryOptions(administrativeCompanyId ?? ""),
    enabled: Boolean(administrativeCompanyId && departmentId),
  })
  const { data: costCenters } = useQuery({
    ...getCostCentersQueryOptions(costCompanyId ?? ""),
    enabled: Boolean(costCompanyId && costCenterId),
  })
  const administrativeCompany = companies?.data.find(
    (company) => company.id === administrativeCompanyId,
  )
  const costCompany = companies?.data.find(
    (company) => company.id === costCompanyId,
  )
  const department = departments?.data.find(
    (candidate) => candidate.id === departmentId,
  )
  const costCenter = costCenters?.data.find(
    (candidate) => candidate.id === costCenterId,
  )
  const costCentersById = new Map(
    costCenters?.data.map((candidate) => [candidate.id, candidate]),
  )
  const departmentScopeLabel = t(
    `employees.filters.${departmentScope === "subtree" ? "includeDescendants" : "currentOnly"}`,
  )
  const costCenterScopeLabel = t(
    `employees.filters.${costCenterScope === "subtree" ? "includeDescendants" : "currentOnly"}`,
  )
  const departmentDetail = departmentId
    ? department
      ? `${department.code} · ${department.name} · ${departmentScopeLabel}${department.is_active ? "" : ` · ${t("administrative.inactive")}`}`
      : t("employees.filters.unavailable", { id: departmentId })
    : t("employees.filters.allDepartments")
  const costCenterDetail = costCenterId
    ? costCenter
      ? `${getCostCenterPath(costCenter, costCentersById)} · ${costCenterScopeLabel}${costCenter.is_active ? "" : ` · ${t("administrative.inactive")}`}`
      : t("employees.filters.unavailable", { id: costCenterId })
    : t("employees.filters.allCostCenters")
  const contexts = [
    {
      key: "administrative",
      label: t("employees.filters.headerAdministrative"),
      company: administrativeCompany,
      selectedId: administrativeCompanyId,
      testId: "header-administrative-filter",
      detail: departmentDetail,
      detailTestId: "header-department-filter",
    },
    {
      key: "cost",
      label: t("employees.filters.headerCost"),
      company: costCompany,
      selectedId: costCompanyId,
      testId: "header-cost-filter",
      detail: costCenterDetail,
      detailTestId: "header-cost-center-filter",
    },
  ]

  return (
    <div
      className="hidden min-w-0 items-center gap-4 lg:flex"
      data-testid="employee-filter-context"
    >
      {contexts.map(
        ({ key, label, company, selectedId, testId, detail, detailTestId }) => (
          <div
            key={key}
            className="flex min-w-0 items-center gap-1 text-xs"
            data-testid={testId}
          >
            <span className="text-muted-foreground">{label}</span>
            <span className="max-w-32 truncate font-medium">
              {company
                ? `${company.code} · ${company.name}`
                : selectedId
                  ? t("employees.filters.unavailable", { id: selectedId })
                  : t("employees.filters.headerAll")}
            </span>
            <span
              className="hidden max-w-48 truncate text-muted-foreground xl:inline"
              title={detail}
              data-testid={detailTestId}
            >
              {detail}
            </span>
            {company && (
              <Badge
                variant={company.is_active ? "default" : "secondary"}
                data-testid={`${testId}-status`}
              >
                {company.is_active
                  ? t("administrative.active")
                  : t("administrative.inactive")}
              </Badge>
            )}
          </div>
        ),
      )}
    </div>
  )
}

export function AppHeader() {
  const { t } = useTranslation()
  const pathname = useRouterState({
    select: (state) => state.location.pathname,
  })
  const companyId = useRouterState({
    select: (state) => {
      const company = (state.location.search as { company?: unknown }).company
      return typeof company === "string" ? company : undefined
    },
  })
  const employeeCompanyIds = useRouterState({
    select: (state) => {
      const search = state.location.search as {
        company?: unknown
        costCompany?: unknown
        department?: unknown
        departmentScope?: unknown
        costCenter?: unknown
        costCenterScope?: unknown
      }
      return {
        administrativeCompanyId:
          typeof search.company === "string" ? search.company : undefined,
        costCompanyId:
          typeof search.costCompany === "string"
            ? search.costCompany
            : undefined,
        departmentId:
          typeof search.department === "string" ? search.department : undefined,
        departmentScope:
          search.departmentScope === "current"
            ? ("current" as const)
            : ("subtree" as const),
        costCenterId:
          typeof search.costCenter === "string" ? search.costCenter : undefined,
        costCenterScope:
          search.costCenterScope === "current"
            ? ("current" as const)
            : ("subtree" as const),
      }
    },
  })
  const companyRoute =
    pathname === "/administrative" ||
    pathname === "/positions" ||
    pathname === "/cost-centers"
      ? pathname
      : undefined
  const keys = breadcrumbs.find(({ prefix }) =>
    pathname.startsWith(prefix),
  )!.keys

  return (
    <div className="flex min-w-0 flex-1 items-center gap-3">
      <div className="flex items-center gap-2" data-testid="header-brand">
        <Logo variant="icon" asLink={false} />
        <span className="hidden font-semibold sm:inline">dawnAI</span>
      </div>
      <ChevronRight className="size-4 text-muted-foreground" />
      <nav
        aria-label={t("breadcrumb.label")}
        className="flex min-w-0 items-center gap-2 text-sm"
        data-testid="business-breadcrumb"
      >
        {keys.map((key, index) => (
          <Fragment key={key}>
            {index > 0 && (
              <ChevronRight className="hidden size-4 text-muted-foreground md:inline" />
            )}
            <span
              className={
                index === keys.length - 1
                  ? "truncate"
                  : "hidden text-muted-foreground md:inline"
              }
            >
              {t(`nav.${key}`)}
            </span>
          </Fragment>
        ))}
      </nav>
      {companyRoute && (
        <CompanySelector companyId={companyId} route={companyRoute} />
      )}
      {pathname === "/employees" && (
        <EmployeeFilterContext {...employeeCompanyIds} />
      )}
    </div>
  )
}
