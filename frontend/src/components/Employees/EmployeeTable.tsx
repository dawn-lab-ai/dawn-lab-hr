import { useQuery } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"
import type { ColumnDef, RowSelectionState } from "@tanstack/react-table"
import { useCallback, useMemo, useState } from "react"
import i18next from "i18next"
import { useTranslation } from "react-i18next"

import type { EmployeePublic } from "@/client"
import {
  DataTable,
  type DataTableFeatures,
} from "@/components/Common/DataTable"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Checkbox } from "@/components/ui/checkbox"
import { Skeleton } from "@/components/ui/skeleton"

import AddEmployee from "./AddEmployee"
import { getEmployeeColumns } from "./columns"
import EmployeeFilters from "./EmployeeFilters"
import { getEmployeesQueryOptions } from "./employeeQueries"
import { type EmployeeSearch, normalizeEmployeeSearch } from "./employeeSearch"
import MigrateEmployeeCost from "./MigrateEmployeeCost"

export default function EmployeeTable({ search }: { search: EmployeeSearch }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [rowSelection, setRowSelection] = useState<RowSelectionState>({})
  const normalized = normalizeEmployeeSearch(search)
  const { data, isPending, isError } = useQuery(
    getEmployeesQueryOptions(search),
  )
  const onSort = useCallback(
    () =>
      void navigate({
        to: "/employees",
        search: (current: EmployeeSearch) => ({
          ...current,
          page: 1,
          sortBy: "code" as const,
          sortOrder: (normalized.sortOrder === "asc" ? "desc" : "asc") as
            | "asc"
            | "desc",
        }),
      }),
    [navigate, normalized.sortOrder],
  )
  const columns = useMemo(() => {
    const selectionColumn: ColumnDef<DataTableFeatures, EmployeePublic> = {
      id: "select",
      header: ({ table }) => (
        <Checkbox
          aria-label={i18next.t("employees.migrateCost.selectAll")}
          data-testid="employee-select-all"
          checked={
            table.getIsAllPageRowsSelected() ||
            (table.getIsSomePageRowsSelected() && "indeterminate")
          }
          onCheckedChange={(value) => table.toggleAllPageRowsSelected(!!value)}
        />
      ),
      cell: ({ row }) => (
        <Checkbox
          aria-label={i18next.t("employees.migrateCost.selectRow", {
            code: row.original.code,
          })}
          data-testid="employee-select"
          checked={row.getIsSelected()}
          disabled={!row.getCanSelect()}
          onCheckedChange={(value) => row.toggleSelected(!!value)}
          onClick={(event) => event.stopPropagation()}
        />
      ),
    }
    return [
      selectionColumn,
      ...getEmployeeColumns({
        sortOrder: normalized.sortOrder,
        onSort,
      }),
    ]
  }, [normalized.sortOrder, onSort])
  const selectedEmployees = useMemo(() => {
    const selectedIds = new Set(Object.keys(rowSelection))
    return (data?.data ?? []).filter((employee) => selectedIds.has(employee.id))
  }, [data, rowSelection])

  return (
    <section
      className="flex flex-col gap-4"
      aria-label={t("employees.list.label")}
      data-testid="employee-section"
    >
      <EmployeeFilters search={search} />
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <h2
            className="text-xl font-semibold"
            data-testid="employee-list-title"
          >
            {t("employees.list.title")}
          </h2>
          {data && (
            <Badge variant="secondary" data-testid="employee-filtered-count">
              {t("employees.list.matching", { count: data.count })}
            </Badge>
          )}
        </div>
        <div className="flex items-center gap-2">
          <MigrateEmployeeCost
            employees={selectedEmployees}
            onCompleted={() => setRowSelection({})}
          />
          <AddEmployee />
        </div>
      </div>
      {isPending && (
        <div className="flex flex-col gap-2" data-testid="employees-loading">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-16 w-full" />
        </div>
      )}
      {isError && (
        <Alert variant="destructive" data-testid="employees-error">
          <AlertTitle>{t("employees.list.loadErrorTitle")}</AlertTitle>
          <AlertDescription>
            {t("employees.list.loadErrorDescription")}
          </AlertDescription>
        </Alert>
      )}
      {data && (
        <div data-testid="employees-ready">
          <DataTable
            columns={columns}
            data={data.data}
            preservePageOnDataChange
            getRowId={(employee) => employee.id}
            rowSelection={{
              state: rowSelection,
              onSelectionChange: setRowSelection,
              enable: (employee) => employee.status !== "terminated",
            }}
            serverPagination={{
              pageIndex: normalized.page - 1,
              pageSize: normalized.pageSize,
              totalCount: data.count,
              onChange: ({ pageIndex, pageSize }) =>
                void navigate({
                  to: "/employees",
                  search: (current: EmployeeSearch) => ({
                    ...current,
                    page: pageSize === normalized.pageSize ? pageIndex + 1 : 1,
                    pageSize,
                  }),
                }),
            }}
            getRowTestId={() => "employee-row"}
            getRowDataAttributes={(employee) => ({
              "data-employee-code": employee.code,
              "data-employee-id": employee.id,
            })}
          />
        </div>
      )}
    </section>
  )
}
