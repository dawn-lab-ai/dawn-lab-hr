import { createFileRoute } from "@tanstack/react-router"
import i18next from "i18next"
import { useTranslation } from "react-i18next"

import EmployeeTable from "@/components/Employees/EmployeeTable"
import { validateEmployeeSearch } from "@/components/Employees/employeeSearch"

export const Route = createFileRoute("/_layout/employees")({
  component: EmployeesPage,
  validateSearch: validateEmployeeSearch,
  head: () => ({ meta: [{ title: i18next.t("employees.headTitle") }] }),
})

function EmployeesPage() {
  const { t } = useTranslation()
  const search = Route.useSearch()
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          {t("employees.title")}
        </h1>
        <p className="text-muted-foreground">{t("employees.description")}</p>
      </div>
      <EmployeeTable search={search} />
    </div>
  )
}
