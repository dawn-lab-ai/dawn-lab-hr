import { Pencil, Plus, Trash2 } from "lucide-react"
import { type FormEvent, useState } from "react"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import {
  companies,
  costCenters,
  type Employee,
  type EmployeeEditorMode,
  getCostCenter,
} from "./data"
import { usePositions } from "./PositionWorkspace"
import { useDepartmentChoices } from "./TreeWorkspace"

export type EmployeeEditorState = {
  mode: EmployeeEditorMode
  employee?: Employee
}

export function NewEmployeeButton({ onClick }: { onClick: () => void }) {
  return (
    <Button onClick={onClick} data-testid="new-employee">
      <Plus />
      新增员工
    </Button>
  )
}

export function EmployeeCrudActions({
  employee,
  onEdit,
  onDelete,
}: {
  employee: Employee
  onEdit: () => void
  onDelete: () => void
}) {
  return (
    <div className="inline-flex items-center gap-1">
      <Button
        variant="outline"
        size="icon-sm"
        title="编辑员工"
        aria-label={`编辑员工：${employee.name}`}
        data-testid={`edit-employee-${employee.id}`}
        onClick={onEdit}
      >
        <Pencil />
      </Button>
      <Button
        variant="ghost"
        size="icon-sm"
        title="删除员工"
        aria-label={`删除员工：${employee.name}`}
        data-testid={`delete-employee-${employee.id}`}
        onClick={onDelete}
      >
        <Trash2 />
      </Button>
    </div>
  )
}

function EmployeeRecordForm({
  editor,
  employees,
  onClose,
  onSave,
}: {
  editor: EmployeeEditorState
  employees: Employee[]
  onClose: () => void
  onSave: (employee: Employee, originalId?: string) => void
}) {
  const current = editor.employee
  const currentCostCenter = getCostCenter(current?.costCenterCode)
  const [id, setId] = useState(current?.id ?? "")
  const [name, setName] = useState(current?.name ?? "")
  const [adminCompany, setAdminCompany] = useState(
    current?.adminCompany ?? companies[0].name,
  )
  const [department, setDepartment] = useState(current?.department ?? "")
  const [position, setPosition] = useState(current?.position ?? "")
  const [costCompany, setCostCompany] = useState(
    currentCostCenter?.company ?? "",
  )
  const [costCenterCode, setCostCenterCode] = useState(
    current?.costCenterCode ?? "",
  )
  const [status, setStatus] = useState<Employee["status"]>(
    current?.status ?? "试用期",
  )
  const [error, setError] = useState("")
  const departmentChoices = useDepartmentChoices(adminCompany)
  const { data: positionData } = usePositions()
  const positionChoices = positionData.filter(
    (position) => position.company === adminCompany,
  )
  const costCenterChoices = costCenters.filter(
    (center) => center.company === costCompany,
  )

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!id.trim() || !name.trim() || !department.trim() || !position.trim()) {
      return
    }
    const duplicate = employees.some(
      (employee) =>
        employee.id.toLowerCase() === id.trim().toLowerCase() &&
        employee.id !== current?.id,
    )
    if (duplicate) {
      setError("工号须在集团内唯一，且不得复用其他员工的工号")
      return
    }
    onSave(
      {
        id: id.trim(),
        name: name.trim(),
        adminCompany,
        department: department.trim(),
        position: position.trim(),
        status,
        costCenterCode: costCenterCode || null,
      },
      current?.id,
    )
  }

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
        <form onSubmit={submit} className="space-y-4">
          <DialogHeader>
            <DialogTitle>
              {editor.mode === "create" ? "新增员工" : "编辑员工"}
            </DialogTitle>
            <DialogDescription>
              工号在集团内唯一；编辑时允许显式纠错，但不得复用其他工号。
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block space-y-1.5" htmlFor="employee-name">
              <span className="text-sm font-medium">姓名</span>
              <Input
                id="employee-name"
                autoFocus
                required
                value={name}
                onChange={(event) => setName(event.target.value)}
                data-testid="employee-name-input"
              />
            </label>
            <label className="block space-y-1.5" htmlFor="employee-code">
              <span className="text-sm font-medium">工号</span>
              <Input
                id="employee-code"
                required
                value={id}
                onChange={(event) => {
                  setId(event.target.value)
                  setError("")
                }}
                data-testid="employee-code-input"
              />
            </label>
            <label className="block space-y-1.5" htmlFor="employee-company">
              <span className="text-sm font-medium">行政公司</span>
              <select
                id="employee-company"
                value={adminCompany}
                onChange={(event) => {
                  setAdminCompany(event.target.value)
                  setDepartment("")
                  setPosition("")
                }}
                className="border-input bg-background h-9 w-full rounded-md border px-3 text-sm"
                data-testid="employee-company-input"
              >
                {companies.map((company) => (
                  <option key={company.code} value={company.name}>
                    {company.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="block space-y-1.5" htmlFor="employee-status">
              <span className="text-sm font-medium">员工状态</span>
              <select
                id="employee-status"
                value={status}
                onChange={(event) =>
                  setStatus(event.target.value as Employee["status"])
                }
                className="border-input bg-background h-9 w-full rounded-md border px-3 text-sm"
                data-testid="employee-status-input"
              >
                {(["试用期", "在职", "离职"] as const).map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
            </label>
            <label className="block space-y-1.5" htmlFor="employee-department">
              <span className="text-sm font-medium">部门</span>
              <select
                id="employee-department"
                required
                value={department}
                onChange={(event) => setDepartment(event.target.value)}
                className="border-input bg-background h-9 w-full rounded-md border px-3 text-sm"
                data-testid="employee-department-input"
              >
                <option value="" disabled>
                  请选择部门
                </option>
                {departmentChoices.map((choice) => (
                  <option
                    key={`${choice.code}-${choice.label}`}
                    value={choice.name}
                  >
                    {choice.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="block space-y-1.5" htmlFor="employee-position">
              <span className="text-sm font-medium">职位</span>
              <select
                id="employee-position"
                required
                value={position}
                onChange={(event) => setPosition(event.target.value)}
                className="border-input bg-background h-9 w-full rounded-md border px-3 text-sm"
                data-testid="employee-position-input"
              >
                <option value="" disabled>
                  请选择职位
                </option>
                {positionChoices.map((choice) => (
                  <option
                    key={`${choice.company}-${choice.code}`}
                    value={choice.name}
                  >
                    {choice.name} · {choice.code}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <section className="space-y-4 rounded-lg border border-amber-500/20 bg-amber-500/[0.035] p-4">
            <div>
              <h3 className="text-sm font-semibold">成本归属（可选）</h3>
              <p className="mt-1 text-xs leading-5 text-muted-foreground">
                成本公司独立于行政公司。可选择任意层级的成本中心，或保持未分配。
              </p>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <label
                className="block space-y-1.5"
                htmlFor="employee-cost-company"
              >
                <span className="text-sm font-medium">成本中心所属公司</span>
                <select
                  id="employee-cost-company"
                  value={costCompany}
                  onChange={(event) => {
                    setCostCompany(event.target.value)
                    setCostCenterCode("")
                  }}
                  className="border-input bg-background h-9 w-full rounded-md border px-3 text-sm"
                  data-testid="employee-cost-company-input"
                >
                  <option value="">请选择公司（未分配时可不选）</option>
                  {companies.map((company) => (
                    <option key={company.code} value={company.name}>
                      {company.name} · {company.code}
                    </option>
                  ))}
                </select>
              </label>
              <label
                className="block space-y-1.5"
                htmlFor="employee-cost-center"
              >
                <span className="text-sm font-medium">成本中心</span>
                <select
                  id="employee-cost-center"
                  value={costCenterCode}
                  disabled={!costCompany}
                  onChange={(event) => setCostCenterCode(event.target.value)}
                  className="border-input bg-background h-9 w-full rounded-md border px-3 text-sm disabled:cursor-not-allowed disabled:opacity-50"
                  data-testid="employee-cost-center-input"
                >
                  <option value="">未分配</option>
                  {costCenterChoices.map((center) => (
                    <option key={center.code} value={center.code}>
                      {center.path.join(" / ")} · {center.code}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </section>
          {error && (
            <p className="text-sm text-destructive" role="alert">
              {error}
            </p>
          )}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              取消
            </Button>
            <Button type="submit" data-testid="save-employee">
              保存
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function EmployeeCrudDialogs({
  editor,
  deleteTarget,
  employees,
  onEditorClose,
  onDeleteClose,
  onSave,
  onConfirmDelete,
}: {
  editor: EmployeeEditorState | null
  deleteTarget: Employee | null
  employees: Employee[]
  onEditorClose: () => void
  onDeleteClose: () => void
  onSave: (employee: Employee, originalId?: string) => void
  onConfirmDelete: (employeeId: string) => void
}) {
  return (
    <>
      {editor && (
        <EmployeeRecordForm
          key={`${editor.mode}-${editor.employee?.id ?? "new"}`}
          editor={editor}
          employees={employees}
          onClose={onEditorClose}
          onSave={onSave}
        />
      )}
      <Dialog
        open={deleteTarget !== null}
        onOpenChange={(open) => !open && onDeleteClose()}
      >
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>删除{deleteTarget?.name}</DialogTitle>
            <DialogDescription>
              仅演示员工删除交互；正式实现仅允许删除无引用的误建档案，存在引用时不得删除。
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={onDeleteClose}>
              取消
            </Button>
            <Button
              variant="destructive"
              data-testid="confirm-delete-employee"
              onClick={() => deleteTarget && onConfirmDelete(deleteTarget.id)}
            >
              确认删除
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  )
}
