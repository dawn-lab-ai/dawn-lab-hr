import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Power } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { AdministrativeService, type DepartmentPublic } from "@/client"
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

import { invalidateDepartmentQueries } from "./departmentQueries"

interface DepartmentStatusActionProps {
  department: DepartmentPublic
  onClose: () => void
}

export default function DepartmentStatusAction({
  department,
  onClose,
}: DepartmentStatusActionProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const action = department.is_active ? "deactivate" : "reactivate"

  const mutation = useMutation({
    mutationFn: () => {
      const options = {
        path: { department_id: department.id },
        body: { version: department.version },
      }
      return department.is_active
        ? AdministrativeService.deactivateDepartment(options)
        : AdministrativeService.reactivateDepartment(options)
    },
    onSuccess: async () => {
      await invalidateDepartmentQueries(
        queryClient,
        department.company_id,
        department.id,
      )
      showSuccessToast(t(`administrative.departments.${action}.toast`), {
        testId: `department-${action}d-toast`,
      })
      setIsOpen(false)
      onClose()
    },
    onError: async (error) => {
      await invalidateDepartmentQueries(
        queryClient,
        department.company_id,
        department.id,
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
        data-testid={`${action}-department`}
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Power />
        {t(`administrative.departments.${action}.title`)}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            mutation.mutate()
          }}
        >
          <DialogHeader>
            <DialogTitle>
              {t(`administrative.departments.${action}.title`)}
            </DialogTitle>
            <DialogDescription>
              {t(`administrative.departments.${action}.description`, {
                code: department.code,
                name: department.name,
              })}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="mt-4">
            <DialogClose asChild>
              <Button
                type="button"
                variant="outline"
                data-testid={`cancel-${action}-department`}
                disabled={mutation.isPending}
              >
                {t("administrative.departments.form.cancel")}
              </Button>
            </DialogClose>
            <LoadingButton
              type="submit"
              data-testid={`confirm-${action}-department`}
              loading={mutation.isPending}
            >
              {t(`administrative.departments.${action}.confirm`)}
            </LoadingButton>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
