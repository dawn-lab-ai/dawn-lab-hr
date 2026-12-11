import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Power } from "lucide-react"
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

interface CompanyStatusActionProps {
  company: CompanyPublic
  onClose: () => void
}

export default function CompanyStatusAction({
  company,
  onClose,
}: CompanyStatusActionProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const action = company.is_active ? "deactivate" : "reactivate"

  const mutation = useMutation({
    mutationFn: () => {
      const options = {
        path: { company_id: company.id },
        body: { version: company.version },
      }
      return company.is_active
        ? AdministrativeService.deactivateCompany(options)
        : AdministrativeService.reactivateCompany(options)
    },
    onSuccess: async () => {
      await invalidateCompanyQueries(queryClient, company.id)
      showSuccessToast(t(`administrative.${action}.toast`), {
        testId: `company-${action}d-toast`,
      })
      setIsOpen(false)
      onClose()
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
        data-testid={`${action}-company`}
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Power />
        {t(`administrative.${action}.title`)}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            mutation.mutate()
          }}
        >
          <DialogHeader>
            <DialogTitle>{t(`administrative.${action}.title`)}</DialogTitle>
            <DialogDescription>
              {t(`administrative.${action}.description`)}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="mt-4">
            <DialogClose asChild>
              <Button
                type="button"
                variant="outline"
                data-testid={`cancel-${action}-company`}
                disabled={mutation.isPending}
              >
                {t("administrative.form.cancel")}
              </Button>
            </DialogClose>
            <LoadingButton
              type="submit"
              data-testid={`confirm-${action}-company`}
              loading={mutation.isPending}
            >
              {t(`administrative.${action}.confirm`)}
            </LoadingButton>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
