import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Trash2 } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { type CostCenterPublic, CostCentersService } from "@/client"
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
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

import { invalidateCostCenterQueries } from "./costCenterQueries"

interface DeleteCostCenterProps {
  costCenter: CostCenterPublic
  hasChildren: boolean
  onClose: () => void
}

export default function DeleteCostCenter({
  costCenter,
  hasChildren,
  onClose,
}: DeleteCostCenterProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()

  const mutation = useMutation({
    mutationFn: () =>
      CostCentersService.deleteCostCenter({
        path: { cost_center_id: costCenter.id },
        body: { version: costCenter.version },
      }),
    onSuccess: async () => {
      queryClient.removeQueries({ queryKey: ["cost-center", costCenter.id] })
      await queryClient.invalidateQueries({
        queryKey: ["cost-centers", costCenter.company_id],
      })
      showSuccessToast(t("costCenters.delete.toast"), {
        testId: "cost-center-deleted-toast",
      })
      setIsOpen(false)
      onClose()
    },
    onError: async (error) => {
      await invalidateCostCenterQueries(
        queryClient,
        costCenter.company_id,
        costCenter.id,
      )
      handleError.call(showErrorToast, error)
    },
  })

  const onOpenChange = (open: boolean) => {
    setIsOpen(open)
    if (!open) onClose()
  }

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
            >
              {t("costCenters.delete.confirm")}
            </LoadingButton>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
