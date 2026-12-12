import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"

import type { CompanyPublic } from "@/client"
import { DataTable } from "@/components/Common/DataTable"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Skeleton } from "@/components/ui/skeleton"

import AddPosition from "./AddPosition"
import { positionColumns } from "./columns"
import { getPositionsQueryOptions } from "./positionQueries"

export default function PositionTable({ company }: { company: CompanyPublic }) {
  const { t } = useTranslation()
  const { data, isPending, isError } = useQuery(
    getPositionsQueryOptions(company.id),
  )

  return (
    <section
      className="flex flex-col gap-4"
      aria-label={t("positions.list.label", {
        code: company.code,
        name: company.name,
      })}
      data-testid="position-section"
    >
      <div className="flex items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2
              className="text-xl font-semibold"
              data-testid="position-list-title"
            >
              {t("positions.list.title")}
            </h2>
            <Badge variant={company.is_active ? "default" : "secondary"}>
              {company.is_active
                ? t("administrative.active")
                : t("administrative.inactive")}
            </Badge>
          </div>
          <p
            className="text-sm text-muted-foreground"
            data-testid="position-list-company"
          >
            {company.code} · {company.name}
          </p>
        </div>
        <AddPosition company={company} />
      </div>
      {isPending && (
        <div className="flex flex-col gap-2" data-testid="positions-loading">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-16 w-full" />
        </div>
      )}
      {isError && (
        <Alert variant="destructive" data-testid="positions-error">
          <AlertTitle>{t("positions.list.loadErrorTitle")}</AlertTitle>
          <AlertDescription>
            {t("positions.list.loadErrorDescription")}
          </AlertDescription>
        </Alert>
      )}
      {data && (
        <div data-testid="positions-ready">
          <DataTable
            columns={positionColumns}
            data={data.data}
            preservePageOnDataChange
            getRowTestId={() => "position-row"}
            getRowDataAttributes={(position) => ({
              "data-position-code": position.code,
              "data-position-id": position.id,
            })}
          />
        </div>
      )}
    </section>
  )
}
