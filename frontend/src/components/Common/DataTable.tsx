import {
  type ColumnDef,
  createPaginatedRowModel,
  flexRender,
  type PaginationState,
  type RowData,
  type RowSelectionState,
  rowPaginationFeature,
  rowSelectionFeature,
  tableFeatures,
  type Updater,
  useTable,
} from "@tanstack/react-table"
import {
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
} from "lucide-react"
import { useLayoutEffect } from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"

const dataTableFeatures = tableFeatures({
  rowPaginationFeature,
  rowSelectionFeature,
  paginatedRowModel: createPaginatedRowModel(),
})

export type DataTableFeatures = typeof dataTableFeatures

interface DataTableProps<TData extends RowData> {
  columns: ColumnDef<DataTableFeatures, TData>[]
  data: TData[]
  preservePageOnDataChange?: boolean
  getRowId?: (data: TData) => string
  rowSelection?: {
    state: RowSelectionState
    onSelectionChange: (
      updater:
        | RowSelectionState
        | ((previous: RowSelectionState) => RowSelectionState),
    ) => void
    enable?: boolean | ((data: TData) => boolean)
  }
  getRowTestId?: (data: TData) => string
  getRowDataAttributes?: (data: TData) => Record<string, string | undefined>
  serverPagination?: {
    pageIndex: number
    pageSize: number
    totalCount: number
    onChange: (pagination: PaginationState) => void
  }
}

export function DataTable<TData extends RowData>({
  columns,
  data,
  preservePageOnDataChange = false,
  getRowId,
  rowSelection,
  getRowTestId,
  getRowDataAttributes,
  serverPagination,
}: DataTableProps<TData>) {
  const { t } = useTranslation()
  const state: Partial<{
    pagination: PaginationState
    rowSelection: RowSelectionState
  }> = {}
  const handlers: {
    onPaginationChange?: (updaterOrValue: Updater<PaginationState>) => void
    onRowSelectionChange?: (updaterOrValue: Updater<RowSelectionState>) => void
    enableRowSelection?: boolean | ((row: { original: TData }) => boolean)
  } = {}
  if (serverPagination) {
    state.pagination = {
      pageIndex: serverPagination.pageIndex,
      pageSize: serverPagination.pageSize,
    }
    handlers.onPaginationChange = (updaterOrValue) => {
      const current = {
        pageIndex: serverPagination.pageIndex,
        pageSize: serverPagination.pageSize,
      }
      serverPagination.onChange(
        typeof updaterOrValue === "function"
          ? updaterOrValue(current)
          : updaterOrValue,
      )
    }
  }
  if (rowSelection) {
    state.rowSelection = rowSelection.state
    handlers.onRowSelectionChange = rowSelection.onSelectionChange
    const enable = rowSelection.enable
    handlers.enableRowSelection =
      enable === undefined
        ? true
        : typeof enable === "function"
          ? (row: { original: TData }) => enable(row.original)
          : enable
  }
  const table = useTable({
    features: dataTableFeatures,
    data,
    columns,
    autoResetPageIndex: serverPagination ? false : !preservePageOnDataChange,
    ...(getRowId ? { getRowId } : {}),
    manualPagination: serverPagination ? true : undefined,
    pageCount: serverPagination
      ? Math.max(
          1,
          Math.ceil(serverPagination.totalCount / serverPagination.pageSize),
        )
      : undefined,
    rowCount: serverPagination?.totalCount,
    state,
    ...handlers,
  })
  const pageCount = table.getPageCount()
  const pageIndex = table.state.pagination.pageIndex
  useLayoutEffect(() => {
    if (!serverPagination && pageIndex >= pageCount) {
      table.setPageIndex(Math.max(0, pageCount - 1))
    }
  }, [pageCount, pageIndex, serverPagination, table])

  const totalCount = serverPagination?.totalCount ?? data.length
  const pageSize = table.state.pagination.pageSize
  const summaryStart = totalCount === 0 ? 0 : pageIndex * pageSize + 1
  const summaryEnd = Math.min((pageIndex + 1) * pageSize, totalCount)

  return (
    <div className="flex flex-col gap-4">
      <Table>
        <TableHeader>
          {table.getHeaderGroups().map((headerGroup) => (
            <TableRow key={headerGroup.id} className="hover:bg-transparent">
              {headerGroup.headers.map((header) => {
                return (
                  <TableHead key={header.id}>
                    {header.isPlaceholder
                      ? null
                      : flexRender(
                          header.column.columnDef.header,
                          header.getContext(),
                        )}
                  </TableHead>
                )
              })}
            </TableRow>
          ))}
        </TableHeader>
        <TableBody>
          {table.getRowModel().rows.length ? (
            table.getRowModel().rows.map((row) => (
              <TableRow
                key={row.id}
                data-testid={getRowTestId?.(row.original)}
                {...getRowDataAttributes?.(row.original)}
              >
                {row.getAllCells().map((cell) => (
                  <TableCell key={cell.id}>
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </TableCell>
                ))}
              </TableRow>
            ))
          ) : (
            <TableRow className="hover:bg-transparent">
              <TableCell
                colSpan={columns.length}
                className="h-32 text-center text-muted-foreground"
              >
                {t("common.noResults")}
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>

      {(serverPagination || table.getPageCount() > 1) && (
        <div
          className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 p-4 border-t bg-muted/20"
          data-testid="table-pagination"
        >
          <div className="flex flex-col sm:flex-row sm:items-center gap-4">
            <div
              className="text-sm text-muted-foreground"
              data-testid="table-entries-summary"
            >
              {t("common.tableSummaryStart", {
                start: summaryStart,
                end: summaryEnd,
              })}
              <span
                data-testid="table-total-count"
                className="font-medium text-foreground"
              >
                {totalCount}
              </span>
              {t("common.tableSummaryEnd")}
            </div>
            <div className="flex items-center gap-x-2">
              <p className="text-sm text-muted-foreground">
                {t("common.rowsPerPage")}
              </p>
              <Select
                value={`${table.state.pagination.pageSize}`}
                onValueChange={(value) => {
                  table.setPageSize(Number(value))
                }}
              >
                <SelectTrigger className="h-8 w-[70px]">
                  <SelectValue placeholder={table.state.pagination.pageSize} />
                </SelectTrigger>
                <SelectContent side="top">
                  {[5, 10, 25, 50].map((pageSize) => (
                    <SelectItem key={pageSize} value={`${pageSize}`}>
                      {pageSize}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="flex items-center gap-x-6">
            <div
              className="flex items-center gap-x-1 text-sm text-muted-foreground"
              data-testid="table-page-summary"
            >
              {t("common.pageSummaryStart")}
              <span
                data-testid="table-page-current"
                className="font-medium text-foreground"
              >
                {table.state.pagination.pageIndex + 1}
              </span>
              {t("common.pageSummaryMiddle")}
              <span
                data-testid="table-page-count"
                className="font-medium text-foreground"
              >
                {table.getPageCount()}
              </span>
              {t("common.pageSummaryEnd")}
            </div>

            <div className="flex items-center gap-x-1">
              <Button
                variant="outline"
                size="sm"
                className="h-8 w-8 p-0"
                data-testid="table-first-page"
                onClick={() => table.setPageIndex(0)}
                disabled={!table.getCanPreviousPage()}
              >
                <span className="sr-only">{t("common.goToFirstPage")}</span>
                <ChevronsLeft className="h-4 w-4" />
              </Button>
              <Button
                variant="outline"
                size="sm"
                className="h-8 w-8 p-0"
                data-testid="table-previous-page"
                onClick={() => table.previousPage()}
                disabled={!table.getCanPreviousPage()}
              >
                <span className="sr-only">{t("common.goToPreviousPage")}</span>
                <ChevronLeft className="h-4 w-4" />
              </Button>
              <Button
                variant="outline"
                size="sm"
                className="h-8 w-8 p-0"
                data-testid="table-next-page"
                onClick={() => table.nextPage()}
                disabled={!table.getCanNextPage()}
              >
                <span className="sr-only">{t("common.goToNextPage")}</span>
                <ChevronRight className="h-4 w-4" />
              </Button>
              <Button
                variant="outline"
                size="sm"
                className="h-8 w-8 p-0"
                data-testid="table-last-page"
                onClick={() => table.setPageIndex(table.getPageCount() - 1)}
                disabled={!table.getCanNextPage()}
              >
                <span className="sr-only">{t("common.goToLastPage")}</span>
                <ChevronsRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
