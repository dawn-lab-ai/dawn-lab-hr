import { useMutation, useQueryClient } from "@tanstack/react-query"
import { FolderInput } from "lucide-react"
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

import { invalidateDepartmentQueries } from "./departmentQueries"

const ROOT_PARENT = "__root_department__"

interface MoveDepartmentProps {
  department: DepartmentPublic
  departments: DepartmentPublic[]
  onClose: () => void
}

function getExcludedIds(
  department: DepartmentPublic,
  departments: DepartmentPublic[],
) {
  const excluded = new Set([department.id])
  const pending = [department.id]
  while (pending.length) {
    const parentId = pending.pop()!
    for (const candidate of departments) {
      if (candidate.parent_id === parentId && !excluded.has(candidate.id)) {
        excluded.add(candidate.id)
        pending.push(candidate.id)
      }
    }
  }
  return excluded
}

function getDepartmentDepth(
  department: DepartmentPublic,
  byId: Map<string, DepartmentPublic>,
) {
  let depth = 0
  let parentId = department.parent_id
  const visited = new Set<string>()
  while (parentId && !visited.has(parentId)) {
    visited.add(parentId)
    const parent = byId.get(parentId)
    if (!parent) break
    depth += 1
    parentId = parent.parent_id
  }
  return depth
}

export default function MoveDepartment({
  department,
  departments,
  onClose,
}: MoveDepartmentProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [parentId, setParentId] = useState(department.parent_id ?? ROOT_PARENT)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const excludedIds = getExcludedIds(department, departments)
  const byId = new Map(
    departments.map((candidate) => [candidate.id, candidate]),
  )

  const mutation = useMutation({
    mutationFn: () =>
      AdministrativeService.moveDepartment({
        path: { department_id: department.id },
        body: {
          parent_id: parentId === ROOT_PARENT ? null : parentId,
          version: department.version,
        },
      }),
    onSuccess: async () => {
      await invalidateDepartmentQueries(
        queryClient,
        department.company_id,
        department.id,
      )
      showSuccessToast(t("administrative.departments.move.toast"), {
        testId: "department-moved-toast",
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
    if (open) {
      setParentId(department.parent_id ?? ROOT_PARENT)
    } else {
      onClose()
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="move-department"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <FolderInput />
        {t("administrative.departments.move.title")}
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
              {t("administrative.departments.move.title")}
            </DialogTitle>
            <DialogDescription>
              {t("administrative.departments.move.description", {
                code: department.code,
                name: department.name,
              })}
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-2 py-4">
            <Label htmlFor="move-department-parent">
              {t("administrative.departments.move.parentLabel")}
            </Label>
            <Select value={parentId} onValueChange={setParentId}>
              <SelectTrigger
                id="move-department-parent"
                className="w-full"
                data-testid="move-department-parent"
                aria-label={t("administrative.departments.move.parentLabel")}
              >
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem
                  value={ROOT_PARENT}
                  data-testid="move-department-root"
                >
                  {t("administrative.departments.move.root")}
                </SelectItem>
                {departments
                  .filter((candidate) => !excludedIds.has(candidate.id))
                  .map((candidate) => {
                    const isCurrentParent =
                      candidate.id === department.parent_id
                    const depth = getDepartmentDepth(candidate, byId)
                    return (
                      <SelectItem
                        key={candidate.id}
                        value={candidate.id}
                        disabled={!candidate.is_active && !isCurrentParent}
                        data-testid="move-parent-option"
                        data-department-id={candidate.id}
                      >
                        {" ".repeat(depth * 2)}
                        {candidate.code} · {candidate.name}
                        {!candidate.is_active &&
                          ` (${t("administrative.inactive")})`}
                      </SelectItem>
                    )
                  })}
              </SelectContent>
            </Select>
            <p className="text-sm text-muted-foreground">
              {t("administrative.departments.move.parentDescription")}
            </p>
          </div>
          <DialogFooter>
            <DialogClose asChild>
              <Button
                type="button"
                variant="outline"
                data-testid="cancel-move-department"
                disabled={mutation.isPending}
              >
                {t("administrative.departments.form.cancel")}
              </Button>
            </DialogClose>
            <LoadingButton
              type="submit"
              data-testid="confirm-move-department"
              loading={mutation.isPending}
            >
              {t("administrative.departments.move.confirm")}
            </LoadingButton>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
