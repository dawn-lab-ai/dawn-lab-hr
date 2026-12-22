import { EllipsisVertical } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import type { EmployeePublic } from "@/client"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

import ConfirmEmployee from "./ConfirmEmployee"
import CorrectEmployeeCode from "./CorrectEmployeeCode"
import CorrectEmployeeDates from "./CorrectEmployeeDates"
import CorrectEmployeeSnapshot from "./CorrectEmployeeSnapshot"
import DeleteEmployee from "./DeleteEmployee"
import EditEmployee from "./EditEmployee"
import RehireEmployee from "./RehireEmployee"
import TerminateEmployee from "./TerminateEmployee"
import TransferEmployee from "./TransferEmployee"

export default function EmployeeActionsMenu({
  employee,
}: {
  employee: EmployeePublic
}) {
  const [open, setOpen] = useState(false)
  const { t } = useTranslation()
  const close = () => setOpen(false)

  return (
    <DropdownMenu open={open} onOpenChange={setOpen}>
      <DropdownMenuTrigger asChild>
        <Button
          aria-label={t("employees.menuLabel", {
            code: employee.code,
            name: employee.name,
          })}
          data-testid="employee-actions-menu"
          variant="ghost"
          size="icon"
        >
          <EllipsisVertical />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <EditEmployee employee={employee} onClose={close} />
        <ConfirmEmployee employee={employee} onClose={close} />
        <TransferEmployee employee={employee} onClose={close} />
        <TerminateEmployee employee={employee} onClose={close} />
        <RehireEmployee employee={employee} onClose={close} />
        <DropdownMenuSeparator />
        <CorrectEmployeeCode employee={employee} onClose={close} />
        <CorrectEmployeeDates employee={employee} onClose={close} />
        <CorrectEmployeeSnapshot employee={employee} onClose={close} />
        <DropdownMenuSeparator />
        <DeleteEmployee employee={employee} onClose={close} />
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
