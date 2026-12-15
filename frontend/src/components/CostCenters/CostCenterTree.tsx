import { useQuery } from "@tanstack/react-query"
import { useMemo } from "react"
import { useTranslation } from "react-i18next"

import type { CompanyPublic, CostCenterPublic } from "@/client"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Skeleton } from "@/components/ui/skeleton"

import AddCostCenter from "./AddCostCenter"
import CostCenterActionsMenu from "./CostCenterActionsMenu"
import { getCostCenterPath } from "./costCenterPaths"
import { getCostCentersQueryOptions } from "./costCenterQueries"

type CostCentersByParent = Map<string | null, CostCenterPublic[]>

interface CostCenterNodeProps {
  company: CompanyPublic
  costCenter: CostCenterPublic
  costCenters: CostCenterPublic[]
  childrenByParent: CostCentersByParent
  byId: Map<string, CostCenterPublic>
}

function CostCenterNode({
  company,
  costCenter,
  costCenters,
  childrenByParent,
  byId,
}: CostCenterNodeProps) {
  const { t } = useTranslation()
  const children = childrenByParent.get(costCenter.id) ?? []
  const path = getCostCenterPath(costCenter, byId)

  return (
    <li
      data-testid="cost-center-item"
      data-cost-center-id={costCenter.id}
      data-cost-center-code={costCenter.code}
      data-parent-id={costCenter.parent_id ?? undefined}
    >
      <div
        className="flex min-w-0 items-center gap-3 rounded-md border bg-card px-3 py-2"
        data-testid="cost-center-node"
        data-cost-center-id={costCenter.id}
        data-cost-center-code={costCenter.code}
      >
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span
              className="font-mono text-sm font-medium"
              data-testid="cost-center-code"
            >
              {costCenter.code}
            </span>
            <span className="truncate" data-testid="cost-center-name">
              {costCenter.name}
            </span>
            <Badge variant={costCenter.is_active ? "default" : "secondary"}>
              {costCenter.is_active
                ? t("administrative.active")
                : t("administrative.inactive")}
            </Badge>
          </div>
          <div
            className="mt-1 text-xs text-muted-foreground"
            data-testid="cost-center-path"
          >
            {path}
          </div>
          {costCenter.note && (
            <div className="mt-1 text-sm" data-testid="cost-center-note">
              {costCenter.note}
            </div>
          )}
          <div
            className="mt-1 text-xs text-muted-foreground"
            data-testid="cost-center-manager"
          >
            {t("costCenters.manager.current")}:{" "}
            {costCenter.manager
              ? `${costCenter.manager.code} · ${costCenter.manager.name} (${t(
                  `employees.status.${costCenter.manager.status}`,
                )})`
              : t("costCenters.manager.unassigned")}
          </div>
          <div
            className="mt-1 text-xs text-muted-foreground"
            data-testid="cost-center-sort-order"
          >
            {t("costCenters.tree.sortOrder", {
              order: costCenter.sort_order,
            })}
          </div>
        </div>
        <AddCostCenter company={company} parent={costCenter} />
        <CostCenterActionsMenu
          costCenter={costCenter}
          costCenters={costCenters}
          hasChildren={children.length > 0}
        />
      </div>
      {children.length > 0 && (
        <ul
          className="ml-5 flex flex-col gap-2 border-l pt-2 pl-4"
          data-testid="cost-center-children"
        >
          {children.map((child) => (
            <CostCenterNode
              key={child.id}
              company={company}
              costCenter={child}
              costCenters={costCenters}
              childrenByParent={childrenByParent}
              byId={byId}
            />
          ))}
        </ul>
      )}
    </li>
  )
}

export default function CostCenterTree({
  company,
}: {
  company: CompanyPublic
}) {
  const { t } = useTranslation()
  const { data, isPending, isError } = useQuery(
    getCostCentersQueryOptions(company.id),
  )
  const costCenters = useMemo(() => data?.data ?? [], [data])
  const byId = useMemo(
    () => new Map(costCenters.map((costCenter) => [costCenter.id, costCenter])),
    [costCenters],
  )
  const childrenByParent = useMemo(() => {
    const grouped: CostCentersByParent = new Map()
    for (const costCenter of costCenters) {
      const siblings = grouped.get(costCenter.parent_id) ?? []
      siblings.push(costCenter)
      grouped.set(costCenter.parent_id, siblings)
    }
    return grouped
  }, [costCenters])
  const roots = childrenByParent.get(null) ?? []

  return (
    <section
      className="flex flex-col gap-4"
      aria-label={t("costCenters.tree.label", {
        code: company.code,
        name: company.name,
      })}
      data-testid="cost-center-section"
    >
      <div className="flex items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2
              className="text-xl font-semibold"
              data-testid="cost-center-tree-title"
            >
              {t("costCenters.tree.title")}
            </h2>
            <Badge variant={company.is_active ? "default" : "secondary"}>
              {company.is_active
                ? t("administrative.active")
                : t("administrative.inactive")}
            </Badge>
          </div>
          <p
            className="text-sm text-muted-foreground"
            data-testid="cost-center-tree-company"
          >
            {company.code} · {company.name}
          </p>
        </div>
        <AddCostCenter company={company} />
      </div>
      {isPending && (
        <div className="flex flex-col gap-2" data-testid="cost-centers-loading">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-16 w-full" />
        </div>
      )}
      {isError && (
        <Alert variant="destructive" data-testid="cost-centers-error">
          <AlertTitle>{t("costCenters.tree.loadErrorTitle")}</AlertTitle>
          <AlertDescription>
            {t("costCenters.tree.loadErrorDescription")}
          </AlertDescription>
        </Alert>
      )}
      {data && (
        <div data-testid="cost-centers-ready">
          {roots.length ? (
            <ul className="flex flex-col gap-2" data-testid="cost-center-tree">
              {roots.map((costCenter) => (
                <CostCenterNode
                  key={costCenter.id}
                  company={company}
                  costCenter={costCenter}
                  costCenters={costCenters}
                  childrenByParent={childrenByParent}
                  byId={byId}
                />
              ))}
            </ul>
          ) : (
            <div className="rounded-md border border-dashed p-8 text-center text-sm text-muted-foreground">
              {t("costCenters.tree.empty")}
            </div>
          )}
        </div>
      )}
    </section>
  )
}
