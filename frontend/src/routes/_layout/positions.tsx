import { useSuspenseQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import i18next from "i18next"
import { Suspense } from "react"
import { useTranslation } from "react-i18next"

import { getCompaniesQueryOptions } from "@/components/Administrative/companyQueries"
import PositionTable from "@/components/Positions/PositionTable"
import { validatePositionSearch } from "@/components/Positions/positionSearch"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Skeleton } from "@/components/ui/skeleton"

export const Route = createFileRoute("/_layout/positions")({
  component: PositionsPage,
  validateSearch: validatePositionSearch,
  head: () => ({ meta: [{ title: i18next.t("positions.headTitle") }] }),
})

function PositionsContent({ companyId }: { companyId: string }) {
  const { t } = useTranslation()
  const { data: companies } = useSuspenseQuery(getCompaniesQueryOptions())
  const company = companies.data.find((candidate) => candidate.id === companyId)

  if (!company) {
    return (
      <Alert variant="destructive" data-testid="selected-company-not-found">
        <AlertDescription>
          {t("errors.ADMIN_ORG_COMPANY_NOT_FOUND")}
        </AlertDescription>
      </Alert>
    )
  }

  return <PositionTable key={company.id} company={company} />
}

function PositionsSection() {
  const { t } = useTranslation()
  const { company } = Route.useSearch()

  if (!company) {
    return (
      <section
        className="rounded-md border border-dashed p-8 text-center"
        data-testid="no-company-selected"
      >
        <h2 className="text-xl font-semibold">{t("positions.list.title")}</h2>
        <p className="mt-2 text-sm text-muted-foreground">
          {t("positions.list.selectCompany")}
        </p>
      </section>
    )
  }

  return (
    <Suspense
      fallback={
        <div className="flex flex-col gap-2" data-testid="positions-loading">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-16 w-full" />
        </div>
      }
    >
      <PositionsContent companyId={company} />
    </Suspense>
  )
}

function PositionsPage() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          {t("positions.title")}
        </h1>
        <p className="text-muted-foreground">{t("positions.description")}</p>
      </div>
      <PositionsSection />
    </div>
  )
}
