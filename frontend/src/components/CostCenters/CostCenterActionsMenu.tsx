import { EllipsisVertical } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { type CostCenterPublic, CostCentersService } from "@/client"
import ManagerAssignment from "@/components/Common/ManagerAssignment"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

import CorrectCostCenterCode from "./CorrectCostCenterCode"
import CostCenterStatusAction from "./CostCenterStatusAction"
import { invalidateCostCenterQueries } from "./costCenterQueries"
import DeleteCostCenter from "./DeleteCostCenter"
import EditCostCenter from "./EditCostCenter"
import MoveCostCenter from "./MoveCostCenter"

interface CostCenterActionsMenuProps {
  costCenter: CostCenterPublic
  costCenters: CostCenterPublic[]
  hasChildren: boolean
}

export default function CostCenterActionsMenu({
  costCenter,
  costCenters,
  hasChildren,
}: CostCenterActionsMenuProps) {
  const [open, setOpen] = useState(false)
  const { t } = useTranslation()
  const close = () => setOpen(false)

  return (
    <DropdownMenu open={open} onOpenChange={setOpen}>
      <DropdownMenuTrigger asChild>
        <Button
          aria-label={t("costCenters.menuLabel", {
            code: costCenter.code,
            name: costCenter.name,
          })}
          data-testid="cost-center-actions"
          variant="ghost"
          size="icon"
        >
          <EllipsisVertical />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <EditCostCenter costCenter={costCenter} onClose={close} />
        <CorrectCostCenterCode costCenter={costCenter} onClose={close} />
        <MoveCostCenter
          costCenter={costCenter}
          costCenters={costCenters}
          onClose={close}
        />
        <ManagerAssignment
          owner={costCenter}
          companyId={costCenter.company_id}
          translationPrefix="costCenters.manager"
          testPrefix="cost-center"
          onClose={close}
          mutateManager={(managerId) =>
            CostCentersService.setCostCenterManager({
              path: { cost_center_id: costCenter.id },
              body: { manager_id: managerId, version: costCenter.version },
            })
          }
          onInvalidated={(queryClient) =>
            invalidateCostCenterQueries(
              queryClient,
              costCenter.company_id,
              costCenter.id,
            )
          }
        />
        <CostCenterStatusAction costCenter={costCenter} onClose={close} />
        <DeleteCostCenter
          costCenter={costCenter}
          hasChildren={hasChildren}
          onClose={close}
        />
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
