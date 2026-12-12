import { useSuspenseQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import i18next from "i18next"
import { Suspense } from "react"
import { useTranslation } from "react-i18next"

import { getCompaniesQueryOptions } from "@/components/Administrative/companyQueries"
import CostCenterTree from "@/components/CostCenters/CostCenterTree"
import { validateCostCenterSearch } from "@/components/CostCenters/costCenterSearch"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Skeleton } from "@/components/ui/skeleton"

export const Route = createFileRoute("/_layout/cost-centers")({
  component: CostCentersPage,
  validateSearch: validateCostCenterSearch,
  head: () => ({ meta: [{ title: i18next.t("costCenters.headTitle") }] }),
})

function CostCentersContent({ companyId }: { companyId: string }) {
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

  return <CostCenterTree key={company.id} company={company} />
}

function CostCentersSection() {
  const { t } = useTranslation()
  const { company } = Route.useSearch()

  if (!company) {
    return (
      <section
        className="rounded-md border border-dashed p-8 text-center"
        data-testid="no-company-selected"
      >
        <h2 className="text-xl font-semibold">{t("costCenters.tree.title")}</h2>
        <p className="mt-2 text-sm text-muted-foreground">
          {t("costCenters.tree.selectCompany")}
        </p>
      </section>
    )
  }

  return (
    <Suspense
      fallback={
        <div className="flex flex-col gap-2" data-testid="cost-centers-loading">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-16 w-full" />
        </div>
      }
    >
      <CostCentersContent companyId={company} />
    </Suspense>
  )
}

function CostCentersPage() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          {t("costCenters.title")}
        </h1>
        <p className="text-muted-foreground">{t("costCenters.description")}</p>
      </div>
      <CostCentersSection />
    </div>
  )
}
