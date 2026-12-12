import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Power } from "lucide-react"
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

interface CostCenterStatusActionProps {
  costCenter: CostCenterPublic
  onClose: () => void
}

export default function CostCenterStatusAction({
  costCenter,
  onClose,
}: CostCenterStatusActionProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const action = costCenter.is_active ? "deactivate" : "reactivate"

  const mutation = useMutation({
    mutationFn: () => {
      const options = {
        path: { cost_center_id: costCenter.id },
        body: { version: costCenter.version },
      }
      return costCenter.is_active
        ? CostCentersService.deactivateCostCenter(options)
        : CostCentersService.reactivateCostCenter(options)
    },
    onSuccess: async () => {
      await invalidateCostCenterQueries(
        queryClient,
        costCenter.company_id,
        costCenter.id,
      )
      showSuccessToast(t(`costCenters.${action}.toast`), {
        testId: `cost-center-${action}d-toast`,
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
        data-testid={`${action}-cost-center`}
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Power />
        {t(`costCenters.${action}.title`)}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            mutation.mutate()
          }}
        >
          <DialogHeader>
            <DialogTitle>{t(`costCenters.${action}.title`)}</DialogTitle>
            <DialogDescription>
              {t(`costCenters.${action}.description`, {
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
                data-testid={`cancel-${action}-cost-center`}
                disabled={mutation.isPending}
              >
                {t("costCenters.form.cancel")}
              </Button>
            </DialogClose>
            <LoadingButton
              type="submit"
              data-testid={`confirm-${action}-cost-center`}
              loading={mutation.isPending}
            >
              {t(`costCenters.${action}.confirm`)}
            </LoadingButton>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
