import type { ColumnDef } from "@tanstack/react-table"
import i18next from "i18next"

import type { PositionPublic } from "@/client"
import type { DataTableFeatures } from "@/components/Common/DataTable"
import { Badge } from "@/components/ui/badge"

import PositionActionsMenu from "./PositionActionsMenu"

export const positionColumns: ColumnDef<DataTableFeatures, PositionPublic>[] = [
  {
    accessorKey: "code",
    header: () => i18next.t("positions.columnCode"),
  },
  {
    accessorKey: "name",
    header: () => i18next.t("positions.columnName"),
  },
  {
    accessorKey: "is_active",
    header: () => i18next.t("positions.columnStatus"),
    cell: ({ row }) => (
      <Badge variant={row.original.is_active ? "default" : "secondary"}>
        {row.original.is_active
          ? i18next.t("administrative.active")
          : i18next.t("administrative.inactive")}
      </Badge>
    ),
  },
  {
    accessorKey: "actions",
    header: () => i18next.t("positions.columnActions"),
    cell: ({ row }) => <PositionActionsMenu position={row.original} />,
  },
]
