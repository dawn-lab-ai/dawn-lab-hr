import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Power } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { type PositionPublic, PositionsService } from "@/client"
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

import { invalidatePositionQueries } from "./positionQueries"

interface PositionStatusActionProps {
  position: PositionPublic
  onClose: () => void
}

export default function PositionStatusAction({
  position,
  onClose,
}: PositionStatusActionProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const action = position.is_active ? "deactivate" : "reactivate"

  const mutation = useMutation({
    mutationFn: () => {
      const options = {
        path: { position_id: position.id },
        body: { version: position.version },
      }
      return position.is_active
        ? PositionsService.deactivatePosition(options)
        : PositionsService.reactivatePosition(options)
    },
    onSuccess: async () => {
      await invalidatePositionQueries(
        queryClient,
        position.company_id,
        position.id,
      )
      showSuccessToast(t(`positions.${action}.toast`), {
        testId: `position-${action}d-toast`,
      })
      setIsOpen(false)
      onClose()
    },
    onError: async (error) => {
      await invalidatePositionQueries(
        queryClient,
        position.company_id,
        position.id,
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
        data-testid={`${action}-position`}
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Power />
        {t(`positions.${action}.title`)}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            mutation.mutate()
          }}
        >
          <DialogHeader>
            <DialogTitle>{t(`positions.${action}.title`)}</DialogTitle>
            <DialogDescription>
              {t(`positions.${action}.description`, {
                code: position.code,
                name: position.name,
              })}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="mt-4">
            <DialogClose asChild>
              <Button
                type="button"
                variant="outline"
                data-testid={`cancel-${action}-position`}
                disabled={mutation.isPending}
              >
                {t("positions.form.cancel")}
              </Button>
            </DialogClose>
            <LoadingButton
              type="submit"
              data-testid={`confirm-${action}-position`}
              loading={mutation.isPending}
            >
              {t(`positions.${action}.confirm`)}
            </LoadingButton>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
