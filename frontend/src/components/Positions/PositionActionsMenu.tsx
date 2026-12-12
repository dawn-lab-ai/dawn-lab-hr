import { EllipsisVertical } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import type { PositionPublic } from "@/client"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

import CorrectPositionCode from "./CorrectPositionCode"
import DeletePosition from "./DeletePosition"
import EditPosition from "./EditPosition"
import PositionStatusAction from "./PositionStatusAction"

export default function PositionActionsMenu({
  position,
}: {
  position: PositionPublic
}) {
  const [open, setOpen] = useState(false)
  const { t } = useTranslation()
  const close = () => setOpen(false)

  return (
    <DropdownMenu open={open} onOpenChange={setOpen}>
      <DropdownMenuTrigger asChild>
        <Button
          aria-label={t("positions.menuLabel", {
            code: position.code,
            name: position.name,
          })}
          data-testid="position-actions"
          variant="ghost"
          size="icon"
        >
          <EllipsisVertical />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <EditPosition position={position} onClose={close} />
        <CorrectPositionCode position={position} onClose={close} />
        <PositionStatusAction position={position} onClose={close} />
        <DeletePosition position={position} onClose={close} />
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
