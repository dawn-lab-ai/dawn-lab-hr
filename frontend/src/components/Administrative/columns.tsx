import type { ColumnDef } from "@tanstack/react-table"
import i18next from "i18next"

import type { CompanyPublic } from "@/client"
import type { DataTableFeatures } from "@/components/Common/DataTable"
import { Badge } from "@/components/ui/badge"

export const companyColumnDefinitions = [
  {
    accessorKey: "code",
    headingKey: "columnCode",
    skeletonClass: "h-4 w-32",
    cell: (company: CompanyPublic) => (
      <span className="font-medium" data-testid="company-code-cell">
        {company.code}
      </span>
    ),
  },
  {
    accessorKey: "name",
    headingKey: "columnName",
    skeletonClass: "h-4 w-40",
    cell: (company: CompanyPublic) => company.name,
  },
  {
    accessorKey: "is_active",
    headingKey: "columnStatus",
    skeletonClass: "h-5 w-20 rounded-full",
    cell: (company: CompanyPublic) => (
      <Badge variant={company.is_active ? "default" : "secondary"}>
        {company.is_active
          ? i18next.t("administrative.active")
          : i18next.t("administrative.inactive")}
      </Badge>
    ),
  },
] as const

export const companyColumns: ColumnDef<DataTableFeatures, CompanyPublic>[] =
  companyColumnDefinitions.map((column) => ({
    accessorKey: column.accessorKey,
    header: () => i18next.t(`administrative.${column.headingKey}`),
    cell: ({ row }) => column.cell(row.original),
  }))
