import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"

import { DataTable } from "@/components/Common/DataTable"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Skeleton } from "@/components/ui/skeleton"

import AddEmployee from "./AddEmployee"
import { employeeColumns } from "./columns"
import { getEmployeesQueryOptions } from "./employeeQueries"

export default function EmployeeTable() {
  const { t } = useTranslation()
  const { data, isPending, isError } = useQuery(getEmployeesQueryOptions())

  return (
    <section
      className="flex flex-col gap-4"
      aria-label={t("employees.list.label")}
      data-testid="employee-section"
    >
      <div className="flex items-center justify-between gap-4">
        <h2 className="text-xl font-semibold" data-testid="employee-list-title">
          {t("employees.list.title")}
        </h2>
        <AddEmployee />
      </div>
      {isPending && (
        <div className="flex flex-col gap-2" data-testid="employees-loading">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-16 w-full" />
        </div>
      )}
      {isError && (
        <Alert variant="destructive" data-testid="employees-error">
          <AlertTitle>{t("employees.list.loadErrorTitle")}</AlertTitle>
          <AlertDescription>
            {t("employees.list.loadErrorDescription")}
          </AlertDescription>
        </Alert>
      )}
      {data && (
        <div data-testid="employees-ready">
          <DataTable
            columns={employeeColumns}
            data={data.data}
            preservePageOnDataChange
            getRowTestId={() => "employee-row"}
            getRowDataAttributes={(employee) => ({
              "data-employee-code": employee.code,
              "data-employee-id": employee.id,
            })}
          />
        </div>
      )}
    </section>
  )
}
