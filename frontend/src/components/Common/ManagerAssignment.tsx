import type { QueryClient } from "@tanstack/react-query"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { UserRoundCheck } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import type { EmployeeResponsibilityPublic } from "@/client"
import { getEmployeeOptionsQueryOptions } from "@/components/Employees/employeeQueries"
import { Alert, AlertDescription } from "@/components/ui/alert"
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
import { Label } from "@/components/ui/label"
import { LoadingButton } from "@/components/ui/loading-button"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

const NO_MANAGER = "__no_manager__"

interface ManagerOwner {
  id: string
  code: string
  name: string
  version: number
  manager_id: string | null
  manager: EmployeeResponsibilityPublic | null
}

interface ManagerAssignmentProps {
  owner: ManagerOwner
  companyId: string
  translationPrefix: string
  testPrefix: string
  onClose: () => void
  mutateManager: (managerId: string | null) => Promise<unknown>
  onInvalidated: (queryClient: QueryClient) => Promise<unknown>
}

export default function ManagerAssignment({
  owner,
  companyId,
  translationPrefix,
  testPrefix,
  onClose,
  mutateManager,
  onInvalidated,
}: ManagerAssignmentProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [managerId, setManagerId] = useState(owner.manager_id ?? NO_MANAGER)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const employeesQuery = useQuery({
    ...getEmployeeOptionsQueryOptions(),
    enabled: isOpen,
  })
  const title = t(
    `${translationPrefix}.${owner.manager ? "replaceTitle" : "assignTitle"}`,
  )

  const invalidateCurrentViews = () =>
    Promise.all([
      onInvalidated(queryClient),
      queryClient.invalidateQueries({ queryKey: ["employees"] }),
      queryClient.invalidateQueries({ queryKey: ["employee"] }),
    ])

  const mutation = useMutation({
    mutationFn: () =>
      mutateManager(managerId === NO_MANAGER ? null : managerId),
    onSuccess: async () => {
      await invalidateCurrentViews()
      showSuccessToast(t(`${translationPrefix}.toast`), {
        testId: `${testPrefix}-manager-updated-toast`,
      })
      setIsOpen(false)
      onClose()
    },
    onError: async (error) => {
      await invalidateCurrentViews()
      handleError.call(showErrorToast, error)
    },
  })

  const onOpenChange = (open: boolean) => {
    setIsOpen(open)
    if (open) {
      setManagerId(owner.manager_id ?? NO_MANAGER)
    } else {
      onClose()
    }
  }

  const employees = (employeesQuery.data?.data ?? []).filter(
    (employee) => employee.company.id === companyId,
  )

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid={`assign-${testPrefix}-manager`}
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <UserRoundCheck />
        {title}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-lg">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            mutation.mutate()
          }}
        >
          <DialogHeader>
            <DialogTitle>{title}</DialogTitle>
            <DialogDescription>
              {t(`${translationPrefix}.description`, {
                code: owner.code,
                name: owner.name,
              })}
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-2 py-4">
            <Label htmlFor={`${testPrefix}-manager-select`}>
              {t(`${translationPrefix}.label`)}
            </Label>
            <Select
              value={managerId}
              onValueChange={setManagerId}
              disabled={employeesQuery.isPending}
            >
              <SelectTrigger
                id={`${testPrefix}-manager-select`}
                className="w-full"
                data-testid={`${testPrefix}-manager-select`}
                aria-label={t(`${translationPrefix}.label`)}
              >
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem
                  value={NO_MANAGER}
                  data-testid={`clear-${testPrefix}-manager`}
                >
                  {t(`${translationPrefix}.unassigned`)}
                </SelectItem>
                {employees.map((employee) => (
                  <SelectItem
                    key={employee.id}
                    value={employee.id}
                    disabled={employee.status === "terminated"}
                    data-testid={`${testPrefix}-manager-option`}
                    data-employee-id={employee.id}
                  >
                    {employee.code} · {employee.name} (
                    {t(`employees.status.${employee.status}`)})
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <p className="text-sm text-muted-foreground">
              {t(`${translationPrefix}.hint`)}
            </p>
            {employeesQuery.isError && (
              <Alert variant="destructive">
                <AlertDescription>
                  {t(`${translationPrefix}.optionsError`)}
                </AlertDescription>
              </Alert>
            )}
          </div>
          <DialogFooter>
            <DialogClose asChild>
              <Button
                type="button"
                variant="outline"
                data-testid={`cancel-${testPrefix}-manager`}
                disabled={mutation.isPending}
              >
                {t(`${translationPrefix}.cancel`)}
              </Button>
            </DialogClose>
            <LoadingButton
              type="submit"
              data-testid={`confirm-${testPrefix}-manager`}
              loading={mutation.isPending}
              disabled={
                employeesQuery.isPending ||
                (employeesQuery.isError && managerId !== NO_MANAGER)
              }
            >
              {t(`${translationPrefix}.confirm`)}
            </LoadingButton>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
