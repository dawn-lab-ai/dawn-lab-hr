import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Trash2 } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { type EmployeePublic, EmployeesService } from "@/client"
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

import { invalidateEmployeeQueries } from "./employeeQueries"

interface DeleteEmployeeProps {
  employee: EmployeePublic
  onClose: () => void
}

export default function DeleteEmployee({
  employee,
  onClose,
}: DeleteEmployeeProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [snapshot, setSnapshot] = useState(employee)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()

  const mutation = useMutation({
    mutationFn: () =>
      EmployeesService.deleteEmployee({
        path: { employee_id: snapshot.id },
        body: { version: snapshot.version },
      }),
    onSuccess: async () => {
      queryClient.removeQueries({ queryKey: ["employee", snapshot.id] })
      await invalidateEmployeeQueries(queryClient)
      showSuccessToast(t("employees.delete.toast"), {
        testId: "employee-deleted-toast",
      })
      setIsOpen(false)
      onClose()
    },
    onError: async (error) => {
      await invalidateEmployeeQueries(queryClient, snapshot.id)
      handleError.call(showErrorToast, error)
    },
  })

  const onOpenChange = (open: boolean) => {
    setIsOpen(open)
    if (open) {
      setSnapshot(employee)
    } else {
      onClose()
    }
  }

  // Terminated employees are never physically deletable; termination is the
  // only way out of an archive, and snapshots stay protected.
  if (employee.status === "terminated") return null

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="delete-employee"
        variant="destructive"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Trash2 />
        {t("employees.delete.title")}
      </DropdownMenuItem>
      <DialogContent
        className="sm:max-w-md"
        data-testid="delete-employee-dialog"
      >
        <form
          onSubmit={(event) => {
            event.preventDefault()
            mutation.mutate()
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("employees.delete.title")}</DialogTitle>
            <DialogDescription>
              {t("employees.delete.description", {
                code: snapshot.code,
                name: snapshot.name,
              })}
            </DialogDescription>
          </DialogHeader>
          <p
            className="text-sm text-muted-foreground"
            data-testid="employee-deletion-hint"
          >
            {t("employees.delete.hint")}
          </p>
          <DialogFooter className="mt-4">
            <DialogClose asChild>
              <Button
                type="button"
                variant="outline"
                data-testid="cancel-delete-employee"
                disabled={mutation.isPending}
              >
                {t("employees.form.cancel")}
              </Button>
            </DialogClose>
            <LoadingButton
              type="submit"
              variant="destructive"
              data-testid="confirm-delete-employee"
              loading={mutation.isPending}
            >
              {t("employees.delete.confirm")}
            </LoadingButton>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
