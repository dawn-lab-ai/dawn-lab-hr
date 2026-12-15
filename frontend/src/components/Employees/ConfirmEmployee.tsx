import { useMutation, useQueryClient } from "@tanstack/react-query"
import { BadgeCheck } from "lucide-react"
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

interface ConfirmEmployeeProps {
  employee: EmployeePublic
  onClose: () => void
}

export default function ConfirmEmployee({
  employee,
  onClose,
}: ConfirmEmployeeProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [snapshot, setSnapshot] = useState(employee)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()

  const mutation = useMutation({
    mutationFn: () =>
      EmployeesService.confirmEmployee({
        path: { employee_id: snapshot.id },
        body: { version: snapshot.version },
      }),
    onSuccess: async (response) => {
      setSnapshot(response.data)
      await invalidateEmployeeQueries(queryClient, snapshot.id)
      showSuccessToast(t("employees.confirm.toast"), {
        testId: "employee-confirmed-toast",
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
    if (open) setSnapshot(employee)
    else onClose()
  }

  if (snapshot.status !== "probation") return null

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="confirm-employee"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <BadgeCheck />
        {t("employees.confirm.title")}
      </DropdownMenuItem>
      <DialogContent
        className="sm:max-w-md"
        data-testid="confirm-employee-dialog"
      >
        <form
          onSubmit={(event) => {
            event.preventDefault()
            mutation.mutate()
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("employees.confirm.title")}</DialogTitle>
            <DialogDescription>
              {t("employees.confirm.description", {
                code: snapshot.code,
                name: snapshot.name,
              })}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="mt-4">
            <DialogClose asChild>
              <Button
                type="button"
                variant="outline"
                data-testid="cancel-confirm-employee"
                disabled={mutation.isPending}
              >
                {t("employees.form.cancel")}
              </Button>
            </DialogClose>
            <LoadingButton
              type="submit"
              data-testid="confirm-employee-submit"
              loading={mutation.isPending}
            >
              {t("employees.confirm.submit")}
            </LoadingButton>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
