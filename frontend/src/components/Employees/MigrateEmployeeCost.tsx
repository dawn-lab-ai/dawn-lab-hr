import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeftRight } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { type EmployeePublic, EmployeesService } from "@/client"
import { getCompaniesQueryOptions } from "@/components/Administrative/companyQueries"
import { getCostCenterPath } from "@/components/CostCenters/costCenterPaths"
import { getCostCentersQueryOptions } from "@/components/CostCenters/costCenterQueries"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { LoadingButton } from "@/components/ui/loading-button"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

import { UNASSIGNED } from "./EmployeeFormControls"
import { invalidateEmployeeQueries } from "./employeeQueries"

interface MigrateEmployeeCostProps {
  employees: EmployeePublic[]
  onCompleted: () => void
}

export default function MigrateEmployeeCost({
  employees,
  onCompleted,
}: MigrateEmployeeCostProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [costCompanyId, setCostCompanyId] = useState("")
  const [costCenterId, setCostCenterId] = useState<string>(UNASSIGNED)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()

  const companiesQuery = useQuery({
    ...getCompaniesQueryOptions(),
    enabled: isOpen,
  })
  const costCentersQuery = useQuery({
    ...getCostCentersQueryOptions(costCompanyId),
    enabled: isOpen && Boolean(costCompanyId),
  })
  const companies = companiesQuery.data?.data ?? []
  const costCenters = costCentersQuery.data?.data ?? []
  const costCenterById = new Map(
    costCenters.map((center) => [center.id, center]),
  )
  const selectedCenter = costCenters.find(
    (center) => center.id === costCenterId,
  )

  const mutation = useMutation({
    mutationFn: () =>
      EmployeesService.migrateEmployeeCostAssignments({
        body: {
          employees: employees.map((employee) => ({
            employee_id: employee.id,
            version: employee.version,
          })),
          cost_center_id: costCenterId === UNASSIGNED ? null : costCenterId,
        },
      }),
    onSuccess: async () => {
      await invalidateEmployeeQueries(queryClient)
      showSuccessToast(t("employees.migrateCost.toast"), {
        testId: "employee-cost-migrated-toast",
      })
      setIsOpen(false)
      onCompleted()
    },
    onError: async (error) => {
      await invalidateEmployeeQueries(queryClient)
      handleError.call(showErrorToast, error)
    },
  })

  const onOpenChange = (open: boolean) => {
    setIsOpen(open)
    if (open) {
      setCostCompanyId("")
      setCostCenterId(UNASSIGNED)
    }
  }

  if (employees.length === 0) return null

  const resetTargetDisabled = mutation.isPending
  const submitDisabled =
    mutation.isPending ||
    (costCenterId !== UNASSIGNED &&
      (!costCompanyId || !selectedCenter?.is_active))

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <Button
        data-testid="migrate-employee-cost"
        onClick={() => onOpenChange(true)}
      >
        <ArrowLeftRight className="mr-2" />
        {t("employees.migrateCost.title")}
      </Button>
      <DialogContent
        className="max-h-[calc(100vh-2rem)] overflow-y-auto sm:max-w-lg"
        data-testid="migrate-employee-cost-dialog"
      >
        <DialogHeader>
          <DialogTitle>{t("employees.migrateCost.title")}</DialogTitle>
          <DialogDescription>
            {t("employees.migrateCost.description", {
              count: employees.length,
            })}
          </DialogDescription>
        </DialogHeader>
        <div className="flex flex-col gap-4 py-2">
          <div
            className="rounded-md border p-3 text-sm"
            data-testid="migrate-cost-selection"
          >
            <p className="font-medium">
              {t("employees.migrateCost.selectedLabel", {
                count: employees.length,
              })}
            </p>
            <p
              className="mt-1 text-muted-foreground"
              data-testid="migrate-cost-selection-codes"
            >
              {employees.map((employee) => employee.code).join(", ")}
            </p>
          </div>
          <div className="space-y-2">
            <label
              className="text-sm font-medium"
              htmlFor="migrate-cost-company"
            >
              {t("employees.migrateCost.targetCompanyLabel")}
            </label>
            <Select
              value={costCompanyId}
              onValueChange={(value) => {
                setCostCompanyId(value)
                setCostCenterId(UNASSIGNED)
              }}
            >
              <SelectTrigger
                id="migrate-cost-company"
                className="w-full"
                aria-label={t("employees.migrateCost.targetCompanyLabel")}
                data-testid="migrate-cost-company"
              >
                <SelectValue
                  placeholder={t(
                    "employees.migrateCost.targetCompanyPlaceholder",
                  )}
                />
              </SelectTrigger>
              <SelectContent>
                {companies.map((company) => (
                  <SelectItem
                    key={company.id}
                    value={company.id}
                    disabled={!company.is_active}
                  >
                    {company.code} · {company.name}
                    {company.is_active
                      ? ""
                      : ` (${t("administrative.inactive")})`}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <label
              className="text-sm font-medium"
              htmlFor="migrate-cost-target"
            >
              {t("employees.migrateCost.targetLabel")}
            </label>
            <Select
              value={costCenterId}
              onValueChange={setCostCenterId}
              disabled={!costCompanyId || costCentersQuery.isPending}
            >
              <SelectTrigger
                id="migrate-cost-target"
                className="w-full"
                aria-label={t("employees.migrateCost.targetLabel")}
                data-testid="migrate-cost-target"
              >
                <SelectValue
                  placeholder={
                    costCompanyId
                      ? t("employees.migrateCost.targetPlaceholder")
                      : t("employees.migrateCost.unassigned")
                  }
                />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={UNASSIGNED}>
                  {t("employees.migrateCost.unassigned")}
                </SelectItem>
                {costCenters.map((center) => (
                  <SelectItem
                    key={center.id}
                    value={center.id}
                    disabled={!center.is_active}
                  >
                    {getCostCenterPath(center, costCenterById)} (
                    {t(
                      center.is_active
                        ? "administrative.active"
                        : "administrative.inactive",
                    )}
                    )
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <p className="text-sm text-muted-foreground">
            {t("employees.migrateCost.hint")}
          </p>
        </div>
        <DialogFooter className="mt-4">
          <DialogClose asChild>
            <Button
              type="button"
              variant="outline"
              data-testid="cancel-migrate-employee-cost"
              disabled={resetTargetDisabled}
            >
              {t("employees.form.cancel")}
            </Button>
          </DialogClose>
          <LoadingButton
            type="button"
            data-testid="confirm-migrate-employee-cost"
            loading={mutation.isPending}
            disabled={submitDisabled}
            onClick={() => mutation.mutate()}
          >
            {t("employees.migrateCost.submit")}
          </LoadingButton>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
