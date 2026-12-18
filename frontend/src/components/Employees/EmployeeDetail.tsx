import { useQuery } from "@tanstack/react-query"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import type { EmployeePublic } from "@/client"
import { getCompaniesQueryOptions } from "@/components/Administrative/companyQueries"
import { formatCostCenterPath } from "@/components/CostCenters/costCenterPaths"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import EmployeeStatusBadge from "./EmployeeStatusBadge"
import { getEmployeeQueryOptions } from "./employeeQueries"

export default function EmployeeDetail({
  employee,
}: {
  employee: EmployeePublic
}) {
  const [isOpen, setIsOpen] = useState(false)
  const { t } = useTranslation()
  const { data } = useQuery({
    ...getEmployeeQueryOptions(employee.id),
    enabled: isOpen,
    initialData: employee,
  })
  const companiesQuery = useQuery({
    ...getCompaniesQueryOptions(),
    enabled: isOpen && Boolean(data?.cost_center),
  })
  const current = data ?? employee
  const costCompany = companiesQuery.data?.data.find(
    (company) => company.id === current.cost_center?.company_id,
  )

  return (
    <Dialog open={isOpen} onOpenChange={setIsOpen}>
      <DialogTrigger asChild>
        <Button
          variant="link"
          className="h-auto p-0 font-medium"
          data-testid="view-employee"
          aria-label={`${t("employees.detail.view")}: ${employee.code}`}
        >
          {employee.code}
        </Button>
      </DialogTrigger>
      <DialogContent
        className="max-h-[calc(100vh-2rem)] overflow-y-auto sm:max-w-2xl"
        data-testid="employee-detail"
      >
        <DialogHeader>
          <DialogTitle>{t("employees.detail.title")}</DialogTitle>
          <DialogDescription>
            {t("employees.detail.description")}
          </DialogDescription>
        </DialogHeader>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-3 py-4 text-sm">
          <dt className="text-muted-foreground">
            {t("employees.form.codeLabel")}
          </dt>
          <dd data-testid="employee-detail-code">{current.code}</dd>
          <dt className="text-muted-foreground">
            {t("employees.form.nameLabel")}
          </dt>
          <dd data-testid="employee-detail-name">{current.name}</dd>
          <dt className="text-muted-foreground">
            {t("employees.detail.identityLabel")}
          </dt>
          <dd
            className="break-all font-mono text-xs"
            data-testid="employee-detail-id"
          >
            {current.id}
          </dd>
          <dt className="text-muted-foreground">
            {t("employees.form.genderLabel")}
          </dt>
          <dd>{t(`employees.gender.${current.gender ?? "unspecified"}`)}</dd>
          <dt className="text-muted-foreground">
            {t("employees.form.statusLabel")}
          </dt>
          <dd>
            <EmployeeStatusBadge status={current.status} />
          </dd>
          <dt className="text-muted-foreground">
            {t("employees.form.hireDateLabel")}
          </dt>
          <dd>{current.hire_date}</dd>
          <dt className="text-muted-foreground">
            {t("employees.detail.terminationDate")}
          </dt>
          <dd data-testid="employee-detail-termination-date">
            {current.termination_date ?? t("employees.detail.notTerminated")}
          </dd>
          {current.status === "terminated" && (
            <>
              <dt className="text-muted-foreground">
                {t("employees.detail.snapshotLabel")}
              </dt>
              <dd
                className="text-muted-foreground"
                data-testid="employee-termination-snapshot"
              >
                {t("employees.detail.snapshotDescription")}
              </dd>
            </>
          )}
          <dt className="text-muted-foreground">
            {t("employees.form.companyLabel")}
          </dt>
          <dd data-testid="employee-detail-company">
            {current.company.code} · {current.company.name}
          </dd>
          <dt className="text-muted-foreground">
            {t("employees.form.departmentLabel")}
          </dt>
          <dd data-testid="employee-detail-department">
            {current.department.code} · {current.department.name}
          </dd>
          <dt className="text-muted-foreground">
            {t("employees.form.positionLabel")}
          </dt>
          <dd data-testid="employee-detail-position">
            {current.position.code} · {current.position.name}
          </dd>
          <dt className="text-muted-foreground">
            {t("employees.form.supervisorLabel")}
          </dt>
          <dd data-testid="employee-detail-supervisor">
            {current.supervisor
              ? `${current.supervisor.code} · ${current.supervisor.name}`
              : t("employees.form.noSupervisor")}
          </dd>
          {current.cost_center && (
            <>
              <dt className="text-muted-foreground">
                {t("employees.form.costCompanyLabel")}
              </dt>
              <dd data-testid="employee-detail-cost-company">
                {costCompany
                  ? `${costCompany.code} · ${costCompany.name}`
                  : current.cost_center.company_id}
              </dd>
            </>
          )}
          <dt className="text-muted-foreground">
            {t("employees.form.costCenterLabel")}
          </dt>
          <dd
            className="flex flex-wrap items-center gap-2"
            data-testid="employee-detail-cost-center"
          >
            {current.cost_center
              ? formatCostCenterPath(current.cost_center.path)
              : t("employees.unassigned")}
            {current.cost_center && (
              <Badge
                variant={
                  current.cost_center.is_active ? "default" : "secondary"
                }
              >
                {current.cost_center.is_active
                  ? t("administrative.active")
                  : t("administrative.inactive")}
              </Badge>
            )}
          </dd>
          <dt className="text-muted-foreground">
            {t("employees.detail.versionLabel")}
          </dt>
          <dd data-testid="employee-detail-version">{current.version}</dd>
        </dl>
        <DialogFooter>
          <DialogClose asChild>
            <Button
              type="button"
              variant="outline"
              data-testid="close-employee-detail"
            >
              {t("common.close")}
            </Button>
          </DialogClose>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
