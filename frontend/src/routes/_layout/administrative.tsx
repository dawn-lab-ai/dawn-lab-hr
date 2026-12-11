import { useSuspenseQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import i18next from "i18next"
import { Suspense } from "react"
import { useTranslation } from "react-i18next"

import { AdministrativeService } from "@/client"
import AddCompany from "@/components/Administrative/AddCompany"
import { companyColumns } from "@/components/Administrative/columns"
import { DataTable } from "@/components/Common/DataTable"
import PendingCompanies from "@/components/Pending/PendingCompanies"

function getCompaniesQueryOptions() {
  return {
    queryKey: ["companies"],
    queryFn: async () => (await AdministrativeService.readCompanies()).data,
  }
}

export const Route = createFileRoute("/_layout/administrative")({
  component: AdministrativeOrganization,
  head: () => ({ meta: [{ title: i18next.t("administrative.headTitle") }] }),
})

function CompaniesContent() {
  const { data: companies } = useSuspenseQuery(getCompaniesQueryOptions())
  return (
    <div data-testid="companies-ready">
      <DataTable
        columns={companyColumns}
        data={companies.data}
        preservePageOnDataChange
      />
    </div>
  )
}

function AdministrativeOrganization() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            {t("administrative.title")}
          </h1>
          <p className="text-muted-foreground">
            {t("administrative.description")}
          </p>
        </div>
        <AddCompany />
      </div>
      <section aria-label={t("administrative.companies")}>
        <Suspense fallback={<PendingCompanies />}>
          <CompaniesContent />
        </Suspense>
      </section>
    </div>
  )
}
