import { useSuspenseQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import i18next from "i18next"
import { Suspense } from "react"
import { useTranslation } from "react-i18next"

import AddCompany from "@/components/Administrative/AddCompany"
import { companyColumns } from "@/components/Administrative/columns"
import { getCompaniesQueryOptions } from "@/components/Administrative/companyQueries"
import { validateAdministrativeSearch } from "@/components/Administrative/companySearch"
import DepartmentTree from "@/components/Administrative/DepartmentTree"
import { DataTable } from "@/components/Common/DataTable"
import PendingCompanies from "@/components/Pending/PendingCompanies"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Skeleton } from "@/components/ui/skeleton"

export const Route = createFileRoute("/_layout/administrative")({
  component: AdministrativeOrganization,
  validateSearch: validateAdministrativeSearch,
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

function DepartmentsContent({ companyId }: { companyId: string }) {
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

  return <DepartmentTree key={company.id} company={company} />
}

function DepartmentsSection() {
  const { t } = useTranslation()
  const { company } = Route.useSearch()

  if (!company) {
    return (
      <section
        className="rounded-md border border-dashed p-8 text-center"
        data-testid="no-company-selected"
      >
        <h2 className="text-xl font-semibold">
          {t("administrative.departments.tree.title")}
        </h2>
        <p className="mt-2 text-sm text-muted-foreground">
          {t("administrative.departments.tree.selectCompany")}
        </p>
      </section>
    )
  }

  return (
    <Suspense
      fallback={
        <div className="flex flex-col gap-2" data-testid="departments-loading">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-16 w-full" />
        </div>
      }
    >
      <DepartmentsContent companyId={company} />
    </Suspense>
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
      <DepartmentsSection />
    </div>
  )
}
