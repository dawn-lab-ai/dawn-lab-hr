import { useTranslation } from "react-i18next"

import { companyColumnDefinitions } from "@/components/Administrative/columns"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"

export default function PendingCompanies() {
  const { t } = useTranslation()
  return (
    <Table data-testid="companies-loading">
      <TableHeader>
        <TableRow>
          {companyColumnDefinitions.map((column) => (
            <TableHead key={column.accessorKey}>
              {t(`administrative.${column.headingKey}`)}
            </TableHead>
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {Array.from({ length: 4 }).map((_, index) => (
          <TableRow key={index}>
            {companyColumnDefinitions.map((column) => (
              <TableCell key={column.accessorKey}>
                <Skeleton className={column.skeletonClass} />
              </TableCell>
            ))}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
