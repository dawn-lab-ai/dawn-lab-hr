import { useQuery } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"
import { RotateCcw } from "lucide-react"
import { useMemo } from "react"
import { useTranslation } from "react-i18next"

import { getCompaniesQueryOptions } from "@/components/Administrative/companyQueries"
import { getDepartmentsQueryOptions } from "@/components/Administrative/departmentQueries"
import { getCostCenterPath } from "@/components/CostCenters/costCenterPaths"
import { getCostCentersQueryOptions } from "@/components/CostCenters/costCenterQueries"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"

import type { EmployeeSearch } from "./employeeSearch"

const ALL = "__all_employee_filter_values__"

export default function EmployeeFilters({
  search,
}: {
  search: EmployeeSearch
}) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const companiesQuery = useQuery(getCompaniesQueryOptions())
  const departmentsQuery = useQuery({
    ...getDepartmentsQueryOptions(search.company ?? ""),
    enabled: Boolean(search.company),
  })
  const costCentersQuery = useQuery({
    ...getCostCentersQueryOptions(search.costCompany ?? ""),
    enabled: Boolean(search.costCompany),
  })
  const companies = companiesQuery.data?.data ?? []
  const departments = departmentsQuery.data?.data ?? []
  const costCenters = costCentersQuery.data?.data ?? []
  const costCentersById = useMemo(
    () => new Map(costCenters.map((costCenter) => [costCenter.id, costCenter])),
    [costCenters],
  )
  const selectedCompany = companies.find(
    (company) => company.id === search.company,
  )
  const selectedCostCompany = companies.find(
    (company) => company.id === search.costCompany,
  )
  const selectedDepartment = departments.find(
    (department) => department.id === search.department,
  )
  const selectedCostCenter = costCenters.find(
    (costCenter) => costCenter.id === search.costCenter,
  )

  const changeFilters = (changes: Partial<EmployeeSearch>) => {
    void navigate({
      to: "/employees",
      search: (current: EmployeeSearch) => ({
        ...current,
        ...changes,
        page: 1,
      }),
    })
  }

  return (
    <section
      className="flex flex-col gap-4 rounded-lg border bg-card p-4"
      aria-label={t("employees.filters.label")}
      data-testid="employee-filters"
    >
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <div className="flex min-w-0 flex-col gap-2">
          <Label htmlFor="employee-company-filter">
            {t("employees.filters.administrativeCompany")}
          </Label>
          <Select
            value={search.company ?? ALL}
            onValueChange={(value) =>
              changeFilters({
                company: value === ALL ? undefined : value,
                department: undefined,
                departmentScope: undefined,
              })
            }
            disabled={companiesQuery.isPending}
          >
            <SelectTrigger
              id="employee-company-filter"
              aria-label={t("employees.filters.administrativeCompany")}
              data-testid="employee-company-filter"
            >
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>
                {t("employees.filters.allAdministrativeCompanies")}
              </SelectItem>
              {companies.map((company) => (
                <SelectItem key={company.id} value={company.id}>
                  {company.code} · {company.name}
                  {company.is_active
                    ? ""
                    : ` (${t("administrative.inactive")})`}
                </SelectItem>
              ))}
              {search.company &&
                !selectedCompany &&
                !companiesQuery.isPending && (
                  <SelectItem value={search.company}>
                    {t("employees.filters.unavailable", { id: search.company })}
                  </SelectItem>
                )}
            </SelectContent>
          </Select>
        </div>

        <div className="flex min-w-0 flex-col gap-2">
          <Label htmlFor="employee-cost-company-filter">
            {t("employees.filters.costCompany")}
          </Label>
          <Select
            value={search.costCompany ?? ALL}
            onValueChange={(value) =>
              changeFilters({
                costCompany: value === ALL ? undefined : value,
                costCenter: undefined,
                costCenterScope: undefined,
              })
            }
            disabled={companiesQuery.isPending}
          >
            <SelectTrigger
              id="employee-cost-company-filter"
              aria-label={t("employees.filters.costCompany")}
              data-testid="employee-cost-company-filter"
            >
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>
                {t("employees.filters.allCostCompanies")}
              </SelectItem>
              {companies.map((company) => (
                <SelectItem key={company.id} value={company.id}>
                  {company.code} · {company.name}
                  {company.is_active
                    ? ""
                    : ` (${t("administrative.inactive")})`}
                </SelectItem>
              ))}
              {search.costCompany &&
                !selectedCostCompany &&
                !companiesQuery.isPending && (
                  <SelectItem value={search.costCompany}>
                    {t("employees.filters.unavailable", {
                      id: search.costCompany,
                    })}
                  </SelectItem>
                )}
            </SelectContent>
          </Select>
        </div>

        <div className="flex min-w-0 flex-col gap-2">
          <Label htmlFor="employee-department-filter">
            {t("employees.filters.department")}
          </Label>
          <Select
            value={search.department ?? ALL}
            onValueChange={(value) =>
              changeFilters({
                department: value === ALL ? undefined : value,
                departmentScope:
                  value === ALL ? undefined : ("subtree" as const),
              })
            }
            disabled={!search.company || departmentsQuery.isPending}
          >
            <SelectTrigger
              id="employee-department-filter"
              aria-label={t("employees.filters.department")}
              data-testid="employee-department-filter"
            >
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>
                {t("employees.filters.allDepartments")}
              </SelectItem>
              {departments.map((department) => (
                <SelectItem key={department.id} value={department.id}>
                  {department.code} · {department.name}
                  {department.is_active
                    ? ""
                    : ` (${t("administrative.inactive")})`}
                </SelectItem>
              ))}
              {search.department &&
                !selectedDepartment &&
                !departmentsQuery.isPending && (
                  <SelectItem value={search.department}>
                    {t("employees.filters.unavailable", {
                      id: search.department,
                    })}
                  </SelectItem>
                )}
            </SelectContent>
          </Select>
          <Select
            value={search.departmentScope ?? "subtree"}
            onValueChange={(value: "subtree" | "current") =>
              changeFilters({ departmentScope: value })
            }
            disabled={!search.department}
          >
            <SelectTrigger
              aria-label={t("employees.filters.departmentScope")}
              data-testid="employee-department-scope"
            >
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="subtree">
                {t("employees.filters.includeDescendants")}
              </SelectItem>
              <SelectItem value="current">
                {t("employees.filters.currentOnly")}
              </SelectItem>
            </SelectContent>
          </Select>
        </div>

        <div className="flex min-w-0 flex-col gap-2">
          <Label htmlFor="employee-cost-center-filter">
            {t("employees.filters.costCenter")}
          </Label>
          <Select
            value={search.costCenter ?? ALL}
            onValueChange={(value) =>
              changeFilters({
                costCenter: value === ALL ? undefined : value,
                costCenterScope:
                  value === ALL ? undefined : ("subtree" as const),
              })
            }
            disabled={!search.costCompany || costCentersQuery.isPending}
          >
            <SelectTrigger
              id="employee-cost-center-filter"
              aria-label={t("employees.filters.costCenter")}
              data-testid="employee-cost-center-filter"
            >
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>
                {t("employees.filters.allCostCenters")}
              </SelectItem>
              {costCenters.map((costCenter) => (
                <SelectItem key={costCenter.id} value={costCenter.id}>
                  {getCostCenterPath(costCenter, costCentersById)}
                  {costCenter.is_active
                    ? ""
                    : ` (${t("administrative.inactive")})`}
                </SelectItem>
              ))}
              {search.costCenter &&
                !selectedCostCenter &&
                !costCentersQuery.isPending && (
                  <SelectItem value={search.costCenter}>
                    {t("employees.filters.unavailable", {
                      id: search.costCenter,
                    })}
                  </SelectItem>
                )}
            </SelectContent>
          </Select>
          <Select
            value={search.costCenterScope ?? "subtree"}
            onValueChange={(value: "subtree" | "current") =>
              changeFilters({ costCenterScope: value })
            }
            disabled={!search.costCenter}
          >
            <SelectTrigger
              aria-label={t("employees.filters.costCenterScope")}
              data-testid="employee-cost-center-scope"
            >
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="subtree">
                {t("employees.filters.includeDescendants")}
              </SelectItem>
              <SelectItem value="current">
                {t("employees.filters.currentOnly")}
              </SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-sm text-muted-foreground">
          {t("employees.filters.hint")}
        </p>
        <Button
          type="button"
          variant="outline"
          size="sm"
          data-testid="reset-employee-filters"
          onClick={() => void navigate({ to: "/employees", search: {} })}
        >
          <RotateCcw />
          {t("employees.filters.reset")}
        </Button>
      </div>
    </section>
  )
}
