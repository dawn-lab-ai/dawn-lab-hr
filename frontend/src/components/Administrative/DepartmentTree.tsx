import { useQuery } from "@tanstack/react-query"
import { useMemo } from "react"
import { useTranslation } from "react-i18next"

import type { CompanyPublic, DepartmentPublic } from "@/client"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Skeleton } from "@/components/ui/skeleton"

import AddDepartment from "./AddDepartment"
import DepartmentActionsMenu from "./DepartmentActionsMenu"
import { getDepartmentsQueryOptions } from "./departmentQueries"

type DepartmentsByParent = Map<string | null, DepartmentPublic[]>

interface DepartmentNodeProps {
  company: CompanyPublic
  department: DepartmentPublic
  departments: DepartmentPublic[]
  childrenByParent: DepartmentsByParent
}

function DepartmentNode({
  company,
  department,
  departments,
  childrenByParent,
}: DepartmentNodeProps) {
  const { t } = useTranslation()
  const children = childrenByParent.get(department.id) ?? []

  return (
    <li
      data-testid="department-item"
      data-department-id={department.id}
      data-department-code={department.code}
      data-parent-id={department.parent_id ?? undefined}
    >
      <div
        className="flex min-w-0 items-center gap-3 rounded-md border bg-card px-3 py-2"
        data-testid="department-node"
        data-department-id={department.id}
        data-department-code={department.code}
      >
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span
              className="font-mono text-sm font-medium"
              data-testid="department-code"
            >
              {department.code}
            </span>
            <span className="truncate" data-testid="department-name">
              {department.name}
            </span>
            <Badge variant={department.is_active ? "default" : "secondary"}>
              {department.is_active
                ? t("administrative.active")
                : t("administrative.inactive")}
            </Badge>
          </div>
          <div
            className="mt-1 text-xs text-muted-foreground"
            data-testid="department-manager"
          >
            {t("administrative.departments.manager.current")}:{" "}
            {department.manager
              ? `${department.manager.code} · ${department.manager.name} (${t(
                  `employees.status.${department.manager.status}`,
                )})`
              : t("administrative.departments.manager.unassigned")}
          </div>
          <div
            className="mt-1 text-xs text-muted-foreground"
            data-testid="department-sort-order"
          >
            {t("administrative.departments.tree.sortOrder", {
              order: department.sort_order,
            })}
          </div>
        </div>
        <AddDepartment company={company} parent={department} />
        <DepartmentActionsMenu
          department={department}
          departments={departments}
          hasChildren={children.length > 0}
        />
      </div>
      {children.length > 0 && (
        <ul
          className="ml-5 flex flex-col gap-2 border-l pt-2 pl-4"
          data-testid="department-children"
        >
          {children.map((child) => (
            <DepartmentNode
              key={child.id}
              company={company}
              department={child}
              departments={departments}
              childrenByParent={childrenByParent}
            />
          ))}
        </ul>
      )}
    </li>
  )
}

export default function DepartmentTree({
  company,
}: {
  company: CompanyPublic
}) {
  const { t } = useTranslation()
  const { data, isPending, isError } = useQuery(
    getDepartmentsQueryOptions(company.id),
  )
  const departments = useMemo(() => data?.data ?? [], [data])
  const childrenByParent = useMemo(() => {
    const grouped: DepartmentsByParent = new Map()
    for (const department of departments) {
      const siblings = grouped.get(department.parent_id) ?? []
      siblings.push(department)
      grouped.set(department.parent_id, siblings)
    }
    return grouped
  }, [departments])
  const roots = childrenByParent.get(null) ?? []

  return (
    <section
      className="flex flex-col gap-4"
      aria-label={t("administrative.departments.tree.label", {
        code: company.code,
        name: company.name,
      })}
      data-testid="department-section"
    >
      <div className="flex items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2
              className="text-xl font-semibold"
              data-testid="department-tree-title"
            >
              {t("administrative.departments.tree.title")}
            </h2>
            <Badge variant={company.is_active ? "default" : "secondary"}>
              {company.is_active
                ? t("administrative.active")
                : t("administrative.inactive")}
            </Badge>
          </div>
          <p
            className="text-sm text-muted-foreground"
            data-testid="department-tree-company"
          >
            {company.code} · {company.name}
          </p>
        </div>
        <AddDepartment company={company} />
      </div>
      {isPending && (
        <div className="flex flex-col gap-2" data-testid="departments-loading">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-16 w-full" />
        </div>
      )}
      {isError && (
        <Alert variant="destructive" data-testid="departments-error">
          <AlertTitle>
            {t("administrative.departments.tree.loadErrorTitle")}
          </AlertTitle>
          <AlertDescription>
            {t("administrative.departments.tree.loadErrorDescription")}
          </AlertDescription>
        </Alert>
      )}
      {data && (
        <div data-testid="departments-ready">
          {roots.length ? (
            <ul className="flex flex-col gap-2" data-testid="department-tree">
              {roots.map((department) => (
                <DepartmentNode
                  key={department.id}
                  company={company}
                  department={department}
                  departments={departments}
                  childrenByParent={childrenByParent}
                />
              ))}
            </ul>
          ) : (
            <div className="rounded-md border border-dashed p-8 text-center text-sm text-muted-foreground">
              {t("administrative.departments.tree.empty")}
            </div>
          )}
        </div>
      )}
    </section>
  )
}
