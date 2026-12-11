import { EllipsisVertical } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import type { DepartmentPublic } from "@/client"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

import CorrectDepartmentCode from "./CorrectDepartmentCode"
import DeleteDepartment from "./DeleteDepartment"
import DepartmentStatusAction from "./DepartmentStatusAction"
import EditDepartment from "./EditDepartment"
import MoveDepartment from "./MoveDepartment"

interface DepartmentActionsMenuProps {
  department: DepartmentPublic
  departments: DepartmentPublic[]
  hasChildren: boolean
}

export default function DepartmentActionsMenu({
  department,
  departments,
  hasChildren,
}: DepartmentActionsMenuProps) {
  const [open, setOpen] = useState(false)
  const { t } = useTranslation()
  const close = () => setOpen(false)

  return (
    <DropdownMenu open={open} onOpenChange={setOpen}>
      <DropdownMenuTrigger asChild>
        <Button
          aria-label={t("administrative.departments.menuLabel", {
            code: department.code,
            name: department.name,
          })}
          data-testid="department-actions"
          variant="ghost"
          size="icon"
        >
          <EllipsisVertical />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <EditDepartment department={department} onClose={close} />
        <CorrectDepartmentCode department={department} onClose={close} />
        <MoveDepartment
          department={department}
          departments={departments}
          onClose={close}
        />
        <DepartmentStatusAction department={department} onClose={close} />
        <DeleteDepartment
          department={department}
          hasChildren={hasChildren}
          onClose={close}
        />
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
