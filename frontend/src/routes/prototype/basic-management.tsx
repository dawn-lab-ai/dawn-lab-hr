import { createFileRoute } from "@tanstack/react-router"
import { useEffect, useRef, useState } from "react"
import {
  type Capability,
  type Employee,
  getCostCenter,
  getEmployee,
  initialEmployees,
  type PrototypeSearch,
  type UpdateSearch,
  type VariantKey,
} from "@/components/Prototype/BasicManagement/data"
import {
  EmployeeCrudDialogs,
  type EmployeeEditorState,
} from "@/components/Prototype/BasicManagement/EmployeeCrudDialogs"
import { PositionDataProvider } from "@/components/Prototype/BasicManagement/PositionWorkspace"
import { PrototypeSwitcher } from "@/components/Prototype/BasicManagement/PrototypeSwitcher"
import { TreeDataProvider } from "@/components/Prototype/BasicManagement/TreeWorkspace"
import VariantA from "@/components/Prototype/BasicManagement/VariantA"
import VariantB from "@/components/Prototype/BasicManagement/VariantB"
import VariantC from "@/components/Prototype/BasicManagement/VariantC"
import { useTheme } from "@/components/theme-provider"

const validVariants: VariantKey[] = ["A", "B", "C"]
const validPages: Capability[] = [
  "organization",
  "positions",
  "employees",
  "cost-centers",
]

const asString = (value: unknown) => (typeof value === "string" ? value : "")

export const Route = createFileRoute("/prototype/basic-management")({
  validateSearch: (search): PrototypeSearch => ({
    variant: validVariants.includes(search.variant as VariantKey)
      ? (search.variant as VariantKey)
      : "A",
    page: validPages.includes(search.page as Capability)
      ? (search.page as Capability)
      : "employees",
    orgCompany: asString(search.orgCompany),
    positionCompany: asString(search.positionCompany),
    costCenterCompany: asString(search.costCenterCompany),
    employeeAdminCompany: asString(search.employeeAdminCompany),
    employeeAdminDepartment: asString(search.employeeAdminDepartment),
    employeeCostCompany: asString(search.employeeCostCompany),
    employeeCostCenter: asString(search.employeeCostCenter),
    employeeCostStatus:
      search.employeeCostStatus === "unassigned" ? "unassigned" : "all",
    employeeId: asString(search.employeeId),
    editor: search.editor === true || search.editor === "true",
    editorCompany: asString(search.editorCompany),
    centerDraft: asString(search.centerDraft) || "none",
  }),
  component: BasicManagementPrototype,
  head: () => ({
    meta: [{ title: "基础管理交互原型 · dawnAI" }],
  }),
})

function BasicManagementPrototype() {
  const search = Route.useSearch()
  const navigate = Route.useNavigate()
  const [employees, setEmployees] = useState(initialEmployees)
  const [employeeEditor, setEmployeeEditor] =
    useState<EmployeeEditorState | null>(null)
  const [employeeDeleteTarget, setEmployeeDeleteTarget] =
    useState<Employee | null>(null)
  const { theme, setTheme } = useTheme()
  const initialTheme = useRef({ theme, setTheme })

  useEffect(() => {
    initialTheme.current.setTheme("light")
    return () => initialTheme.current.setTheme(initialTheme.current.theme)
  }, [])

  useEffect(() => {
    console.info("[基础管理原型] 完整查询状态", search)
  }, [search])

  const updateSearch: UpdateSearch = (patch, options) => {
    void navigate({
      to: "/prototype/basic-management",
      search: { ...search, ...patch },
      replace: options?.replace ?? true,
    })
  }

  const openEditor = (employeeId: string) => {
    const employee = getEmployee(employees, employeeId)
    const center = getCostCenter(employee?.costCenterCode)
    updateSearch(
      {
        employeeId,
        editor: true,
        editorCompany: center?.company ?? "",
        centerDraft: center?.code ?? "none",
      },
      { replace: false },
    )
  }

  const closeEditor = () => updateSearch({ editor: false })

  const saveAssignment = () => {
    const nextCenter =
      search.centerDraft === "none" ? null : getCostCenter(search.centerDraft)
    if (search.centerDraft !== "none" && !nextCenter) return

    setEmployees((current) =>
      current.map((employee) =>
        employee.id === search.employeeId
          ? { ...employee, costCenterCode: nextCenter?.code ?? null }
          : employee,
      ),
    )
    updateSearch({ editor: false })
  }

  const openEmployeeEditor = (mode: "create" | "edit", employeeId?: string) => {
    setEmployeeEditor({
      mode,
      employee: employeeId ? getEmployee(employees, employeeId) : undefined,
    })
  }

  const openEmployeeDelete = (employeeId: string) => {
    setEmployeeDeleteTarget(getEmployee(employees, employeeId) ?? null)
  }

  const saveEmployee = (employee: Employee, originalId?: string) => {
    setEmployees((current) =>
      originalId
        ? current.map((item) => (item.id === originalId ? employee : item))
        : [...current, employee],
    )
    if (originalId && search.employeeId === originalId) {
      updateSearch({ employeeId: employee.id })
    }
    setEmployeeEditor(null)
  }

  const confirmEmployeeDelete = (employeeId: string) => {
    setEmployees((current) =>
      current.filter((employee) => employee.id !== employeeId),
    )
    if (search.employeeId === employeeId) {
      updateSearch({ employeeId: "", editor: false })
    }
    setEmployeeDeleteTarget(null)
  }

  const variantProps = {
    search,
    employees,
    updateSearch,
    openEditor,
    closeEditor,
    saveAssignment,
    openEmployeeEditor,
    openEmployeeDelete,
  }

  return (
    <TreeDataProvider>
      <PositionDataProvider>
        {search.variant === "A" && <VariantA {...variantProps} />}
        {search.variant === "B" && <VariantB {...variantProps} />}
        {search.variant === "C" && <VariantC {...variantProps} />}
        <EmployeeCrudDialogs
          editor={employeeEditor}
          deleteTarget={employeeDeleteTarget}
          employees={employees}
          onEditorClose={() => setEmployeeEditor(null)}
          onDeleteClose={() => setEmployeeDeleteTarget(null)}
          onSave={saveEmployee}
          onConfirmDelete={confirmEmployeeDelete}
        />
        <PrototypeSwitcher
          search={search}
          updateSearch={updateSearch}
          employees={employees}
        />
      </PositionDataProvider>
    </TreeDataProvider>
  )
}
