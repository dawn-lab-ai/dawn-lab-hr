import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Trash2 } from "lucide-react"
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

interface DeletePositionProps {
  position: PositionPublic
  onClose: () => void
}

export default function DeletePosition({
  position,
  onClose,
}: DeletePositionProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()

  const mutation = useMutation({
    mutationFn: () =>
      PositionsService.deletePosition({
        path: { position_id: position.id },
        body: { version: position.version },
      }),
    onSuccess: async () => {
      queryClient.removeQueries({ queryKey: ["position", position.id] })
      await queryClient.invalidateQueries({
        queryKey: ["positions", position.company_id],
      })
      showSuccessToast(t("positions.delete.toast"), {
        testId: "position-deleted-toast",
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
        data-testid="delete-position"
        variant="destructive"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Trash2 />
        {t("positions.delete.title")}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            mutation.mutate()
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("positions.delete.title")}</DialogTitle>
            <DialogDescription>
              {t("positions.delete.description", {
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
                data-testid="cancel-delete-position"
                disabled={mutation.isPending}
              >
                {t("positions.form.cancel")}
              </Button>
            </DialogClose>
            <LoadingButton
              type="submit"
              variant="destructive"
              data-testid="confirm-delete-position"
              loading={mutation.isPending}
            >
              {t("positions.delete.confirm")}
            </LoadingButton>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
