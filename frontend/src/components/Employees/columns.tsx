import type { ColumnDef } from "@tanstack/react-table"
import i18next from "i18next"

import type { EmployeePublic } from "@/client"
import type { DataTableFeatures } from "@/components/Common/DataTable"
import { formatCostCenterPath } from "@/components/CostCenters/costCenterPaths"

import EmployeeActionsMenu from "./EmployeeActionsMenu"
import EmployeeDetail from "./EmployeeDetail"
import EmployeeStatusBadge from "./EmployeeStatusBadge"

export const employeeColumns: ColumnDef<DataTableFeatures, EmployeePublic>[] = [
  {
    accessorKey: "code",
    header: () => i18next.t("employees.columnCode"),
    cell: ({ row }) => <EmployeeDetail employee={row.original} />,
  },
  {
    accessorKey: "name",
    header: () => i18next.t("employees.columnName"),
  },
  {
    accessorKey: "company",
    header: () => i18next.t("employees.columnCompany"),
    cell: ({ row }) =>
      `${row.original.company.code} · ${row.original.company.name}`,
  },
  {
    accessorKey: "department",
    header: () => i18next.t("employees.columnDepartment"),
    cell: ({ row }) =>
      `${row.original.department.code} · ${row.original.department.name}`,
  },
  {
    accessorKey: "position",
    header: () => i18next.t("employees.columnPosition"),
    cell: ({ row }) =>
      `${row.original.position.code} · ${row.original.position.name}`,
  },
  {
    accessorKey: "supervisor",
    header: () => i18next.t("employees.columnSupervisor"),
    cell: ({ row }) =>
      row.original.supervisor
        ? `${row.original.supervisor.code} · ${row.original.supervisor.name}`
        : i18next.t("employees.form.noSupervisor"),
  },
  {
    accessorKey: "cost_center",
    header: () => i18next.t("employees.columnCostCenter"),
    cell: ({ row }) =>
      row.original.cost_center
        ? formatCostCenterPath(row.original.cost_center.path)
        : i18next.t("employees.unassigned"),
  },
  {
    accessorKey: "status",
    header: () => i18next.t("employees.columnStatus"),
    cell: ({ row }) => <EmployeeStatusBadge status={row.original.status} />,
  },
  {
    accessorKey: "hire_date",
    header: () => i18next.t("employees.columnHireDate"),
  },
  {
    accessorKey: "actions",
    header: () => i18next.t("employees.columnActions"),
    cell: ({ row }) => <EmployeeActionsMenu employee={row.original} />,
  },
]
