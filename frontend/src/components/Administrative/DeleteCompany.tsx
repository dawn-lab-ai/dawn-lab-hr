import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Trash2 } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { AdministrativeService, type CompanyPublic } from "@/client"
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

import { invalidateCompanyQueries } from "./companyQueries"

interface DeleteCompanyProps {
  company: CompanyPublic
  onClose: () => void
  onDeleted?: () => void
}

export default function DeleteCompany({
  company,
  onClose,
  onDeleted,
}: DeleteCompanyProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()

  const mutation = useMutation({
    mutationFn: () =>
      AdministrativeService.deleteCompany({
        path: { company_id: company.id },
        body: { version: company.version },
      }),
    onSuccess: async () => {
      queryClient.removeQueries({ queryKey: ["company", company.id] })
      await queryClient.invalidateQueries({ queryKey: ["companies"] })
      showSuccessToast(t("administrative.delete.toast"), {
        testId: "company-deleted-toast",
      })
      setIsOpen(false)
      onClose()
      onDeleted?.()
    },
    onError: async (error) => {
      await invalidateCompanyQueries(queryClient, company.id)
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
        data-testid="delete-company"
        variant="destructive"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Trash2 />
        {t("administrative.delete.title")}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            mutation.mutate()
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("administrative.delete.title")}</DialogTitle>
            <DialogDescription>
              {t("administrative.delete.description")}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="mt-4">
            <DialogClose asChild>
              <Button
                type="button"
                variant="outline"
                data-testid="cancel-delete-company"
                disabled={mutation.isPending}
              >
                {t("administrative.form.cancel")}
              </Button>
            </DialogClose>
            <LoadingButton
              type="submit"
              variant="destructive"
              data-testid="confirm-delete-company"
              loading={mutation.isPending}
            >
              {t("administrative.delete.confirm")}
            </LoadingButton>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
