import { useMutation, useQueryClient } from "@tanstack/react-query"
import { FolderInput } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { type CostCenterPublic, CostCentersService } from "@/client"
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

import { getCostCenterPath } from "./costCenterPaths"
import { invalidateCostCenterQueries } from "./costCenterQueries"

const ROOT_PARENT = "__root_cost_center__"

interface MoveCostCenterProps {
  costCenter: CostCenterPublic
  costCenters: CostCenterPublic[]
  onClose: () => void
}

function getExcludedIds(
  costCenter: CostCenterPublic,
  costCenters: CostCenterPublic[],
) {
  const excluded = new Set([costCenter.id])
  const pending = [costCenter.id]
  while (pending.length) {
    const parentId = pending.pop()!
    for (const candidate of costCenters) {
      if (candidate.parent_id === parentId && !excluded.has(candidate.id)) {
        excluded.add(candidate.id)
        pending.push(candidate.id)
      }
    }
  }
  return excluded
}

export default function MoveCostCenter({
  costCenter,
  costCenters,
  onClose,
}: MoveCostCenterProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [parentId, setParentId] = useState(costCenter.parent_id ?? ROOT_PARENT)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const excludedIds = getExcludedIds(costCenter, costCenters)
  const byId = new Map(
    costCenters.map((candidate) => [candidate.id, candidate]),
  )

  const mutation = useMutation({
    mutationFn: () =>
      CostCentersService.moveCostCenter({
        path: { cost_center_id: costCenter.id },
        body: {
          parent_id: parentId === ROOT_PARENT ? null : parentId,
          version: costCenter.version,
        },
      }),
    onSuccess: async () => {
      await invalidateCostCenterQueries(
        queryClient,
        costCenter.company_id,
        costCenter.id,
      )
      showSuccessToast(t("costCenters.move.toast"), {
        testId: "cost-center-moved-toast",
      })
      setIsOpen(false)
      onClose()
    },
    onError: async (error) => {
      await invalidateCostCenterQueries(
        queryClient,
        costCenter.company_id,
        costCenter.id,
      )
      handleError.call(showErrorToast, error)
    },
  })

  const onOpenChange = (open: boolean) => {
    setIsOpen(open)
    if (open) {
      setParentId(costCenter.parent_id ?? ROOT_PARENT)
    } else {
      onClose()
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="move-cost-center"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <FolderInput />
        {t("costCenters.move.title")}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            mutation.mutate()
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("costCenters.move.title")}</DialogTitle>
            <DialogDescription>
              {t("costCenters.move.description", {
                code: costCenter.code,
                name: costCenter.name,
              })}
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-2 py-4">
            <Label htmlFor="move-cost-center-parent">
              {t("costCenters.move.parentLabel")}
            </Label>
            <Select value={parentId} onValueChange={setParentId}>
              <SelectTrigger
                id="move-cost-center-parent"
                className="w-full"
                data-testid="move-cost-center-parent"
                aria-label={t("costCenters.move.parentLabel")}
              >
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem
                  value={ROOT_PARENT}
                  data-testid="move-cost-center-root"
                >
                  {t("costCenters.move.root")}
                </SelectItem>
                {costCenters
                  .filter((candidate) => !excludedIds.has(candidate.id))
                  .map((candidate) => {
                    const isCurrentParent =
                      candidate.id === costCenter.parent_id
                    return (
                      <SelectItem
                        key={candidate.id}
                        value={candidate.id}
                        disabled={!candidate.is_active && !isCurrentParent}
                        data-testid="move-parent-option"
                        data-cost-center-id={candidate.id}
                      >
                        {getCostCenterPath(candidate, byId)}
                        {!candidate.is_active &&
                          ` (${t("administrative.inactive")})`}
                      </SelectItem>
                    )
                  })}
              </SelectContent>
            </Select>
            <p className="text-sm text-muted-foreground">
              {t("costCenters.move.parentDescription")}
            </p>
          </div>
          <DialogFooter>
            <DialogClose asChild>
              <Button
                type="button"
                variant="outline"
                data-testid="cancel-move-cost-center"
                disabled={mutation.isPending}
              >
                {t("costCenters.form.cancel")}
              </Button>
            </DialogClose>
            <LoadingButton
              type="submit"
              data-testid="confirm-move-cost-center"
              loading={mutation.isPending}
            >
              {t("costCenters.move.confirm")}
            </LoadingButton>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
