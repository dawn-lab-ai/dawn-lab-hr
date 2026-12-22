import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Trash2 } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { type CostCenterPublic, CostCentersService } from "@/client"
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
import { DropdownMenuItem } from "@/components/ui/dropdown-menu"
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

import { invalidateCostCenterQueries } from "./costCenterQueries"

interface DeleteCostCenterProps {
  costCenter: CostCenterPublic
  hasChildren: boolean
  onClose: () => void
}

type DeletionMode = "delete" | "migrate"

const UNASSIGNED = "__unassigned__"

export default function DeleteCostCenter({
  costCenter,
  hasChildren,
  onClose,
}: DeleteCostCenterProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [mode, setMode] = useState<DeletionMode>("delete")
  const [targetCompanyId, setTargetCompanyId] = useState("")
  const [targetCostCenterId, setTargetCostCenterId] = useState(UNASSIGNED)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()

  const companiesQuery = useQuery({
    ...getCompaniesQueryOptions(),
    enabled: isOpen,
  })
  const targetCentersQuery = useQuery({
    ...getCostCentersQueryOptions(targetCompanyId),
    enabled: isOpen && mode === "migrate" && Boolean(targetCompanyId),
  })
  const companies = companiesQuery.data?.data ?? []
  const targetCenters = (targetCentersQuery.data?.data ?? []).filter(
    (center) => center.id !== costCenter.id,
  )
  const targetCenterById = new Map(
    targetCenters.map((center) => [center.id, center]),
  )
  const selectedTarget = targetCenters.find(
    (center) => center.id === targetCostCenterId,
  )

  const mutation = useMutation({
    mutationFn: () => {
      if (mode === "migrate") {
        return CostCentersService.migrateAndDeleteCostCenter({
          path: { cost_center_id: costCenter.id },
          body: {
            target_cost_center_id:
              targetCostCenterId === UNASSIGNED ? null : targetCostCenterId,
            version: costCenter.version,
          },
        })
      }
      return CostCentersService.deleteCostCenter({
        path: { cost_center_id: costCenter.id },
        body: { version: costCenter.version },
      })
    },
    onSuccess: async () => {
      queryClient.removeQueries({ queryKey: ["cost-center", costCenter.id] })
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["employees"] }),
        queryClient.invalidateQueries({ queryKey: ["employee"] }),
      ])
      await invalidateCostCenterQueries(
        queryClient,
        costCenter.company_id,
        costCenter.id,
      )
      showSuccessToast(
        mode === "migrate"
          ? t("costCenters.delete.migratedToast")
          : t("costCenters.delete.toast"),
        {
          testId: "cost-center-deleted-toast",
        },
      )
      setIsOpen(false)
      onClose()
    },
    onError: async (error) => {
      await Promise.all([
        invalidateCostCenterQueries(
          queryClient,
          costCenter.company_id,
          costCenter.id,
        ),
        queryClient.invalidateQueries({ queryKey: ["employees"] }),
        queryClient.invalidateQueries({ queryKey: ["employee"] }),
      ])
      handleError.call(showErrorToast, error)
    },
  })

  const onOpenChange = (open: boolean) => {
    setIsOpen(open)
    if (!open) {
      onClose()
    } else {
      setMode("delete")
      setTargetCompanyId("")
      setTargetCostCenterId(UNASSIGNED)
    }
  }

  const migrateSubmitDisabled =
    targetCostCenterId !== UNASSIGNED &&
    (!targetCompanyId || !selectedTarget?.is_active)

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="delete-cost-center"
        variant="destructive"
        disabled={hasChildren}
        title={hasChildren ? t("costCenters.delete.leafOnly") : undefined}
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Trash2 />
        {t("costCenters.delete.title")}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            mutation.mutate()
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("costCenters.delete.title")}</DialogTitle>
            <DialogDescription>
              {t("costCenters.delete.description", {
                code: costCenter.code,
                name: costCenter.name,
              })}
            </DialogDescription>
          </DialogHeader>
          <div className="mt-4 flex flex-col gap-3">
            <div className="space-y-2">
              <label
                className="text-sm font-medium"
                htmlFor="cost-center-delete-mode"
              >
                {t("costCenters.delete.modeLabel")}
              </label>
              <Select
                value={mode}
                onValueChange={(value) => setMode(value as DeletionMode)}
              >
                <SelectTrigger
                  id="cost-center-delete-mode"
                  className="w-full"
                  aria-label={t("costCenters.delete.modeLabel")}
                  data-testid="cost-center-delete-mode"
                >
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="delete">
                    {t("costCenters.delete.modePlain")}
                  </SelectItem>
                  <SelectItem value="migrate">
                    {t("costCenters.delete.modeMigrate")}
                  </SelectItem>
                </SelectContent>
              </Select>
            </div>
            {mode === "migrate" && (
              <>
                <div className="space-y-2">
                  <label
                    className="text-sm font-medium"
                    htmlFor="migrate-delete-company"
                  >
                    {t("costCenters.delete.targetCompanyLabel")}
                  </label>
                  <Select
                    value={targetCompanyId}
                    onValueChange={(value) => {
                      setTargetCompanyId(value)
                      setTargetCostCenterId(UNASSIGNED)
                    }}
                  >
                    <SelectTrigger
                      id="migrate-delete-company"
                      className="w-full"
                      aria-label={t("costCenters.delete.targetCompanyLabel")}
                      data-testid="migrate-delete-company"
                    >
                      <SelectValue
                        placeholder={t("costCenters.delete.targetCompanyLabel")}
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
                    htmlFor="migrate-delete-target"
                  >
                    {t("costCenters.delete.targetLabel")}
                  </label>
                  <Select
                    value={targetCostCenterId}
                    onValueChange={setTargetCostCenterId}
                    disabled={!targetCompanyId || targetCentersQuery.isPending}
                  >
                    <SelectTrigger
                      id="migrate-delete-target"
                      className="w-full"
                      aria-label={t("costCenters.delete.targetLabel")}
                      data-testid="migrate-delete-target"
                    >
                      <SelectValue
                        placeholder={
                          targetCompanyId
                            ? t("costCenters.delete.targetPlaceholder")
                            : t("costCenters.delete.targetUnassigned")
                        }
                      />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value={UNASSIGNED}>
                        {t("costCenters.delete.targetUnassigned")}
                      </SelectItem>
                      {targetCenters.map((center) => (
                        <SelectItem
                          key={center.id}
                          value={center.id}
                          disabled={!center.is_active}
                        >
                          {getCostCenterPath(center, targetCenterById)} (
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
                  {t("costCenters.delete.migrateHint")}
                </p>
              </>
            )}
          </div>
          <DialogFooter className="mt-4">
            <DialogClose asChild>
              <Button
                type="button"
                variant="outline"
                data-testid="cancel-delete-cost-center"
                disabled={mutation.isPending}
              >
                {t("costCenters.form.cancel")}
              </Button>
            </DialogClose>
            <LoadingButton
              type="submit"
              variant="destructive"
              data-testid="confirm-delete-cost-center"
              loading={mutation.isPending}
              disabled={mode === "migrate" && migrateSubmitDisabled}
            >
              {mode === "migrate"
                ? t("costCenters.delete.migrateConfirm")
                : t("costCenters.delete.confirm")}
            </LoadingButton>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
