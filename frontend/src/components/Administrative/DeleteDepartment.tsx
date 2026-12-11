import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Trash2 } from "lucide-react"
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

interface DeleteDepartmentProps {
  department: DepartmentPublic
  hasChildren: boolean
  onClose: () => void
}

export default function DeleteDepartment({
  department,
  hasChildren,
  onClose,
}: DeleteDepartmentProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()

  const mutation = useMutation({
    mutationFn: () =>
      AdministrativeService.deleteDepartment({
        path: { department_id: department.id },
        body: { version: department.version },
      }),
    onSuccess: async () => {
      queryClient.removeQueries({ queryKey: ["department", department.id] })
      await queryClient.invalidateQueries({
        queryKey: ["departments", department.company_id],
      })
      showSuccessToast(t("administrative.departments.delete.toast"), {
        testId: "department-deleted-toast",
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
        data-testid="delete-department"
        variant="destructive"
        disabled={hasChildren}
        title={
          hasChildren
            ? t("administrative.departments.delete.leafOnly")
            : undefined
        }
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Trash2 />
        {t("administrative.departments.delete.title")}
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
              {t("administrative.departments.delete.title")}
            </DialogTitle>
            <DialogDescription>
              {t("administrative.departments.delete.description", {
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
                data-testid="cancel-delete-department"
                disabled={mutation.isPending}
              >
                {t("administrative.departments.form.cancel")}
              </Button>
            </DialogClose>
            <LoadingButton
              type="submit"
              variant="destructive"
              data-testid="confirm-delete-department"
              loading={mutation.isPending}
            >
              {t("administrative.departments.delete.confirm")}
            </LoadingButton>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
