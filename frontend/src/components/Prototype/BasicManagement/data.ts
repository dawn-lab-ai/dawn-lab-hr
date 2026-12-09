export type VariantKey = "A" | "B" | "C"
export type Capability =
  | "organization"
  | "positions"
  | "employees"
  | "cost-centers"
export type EmployeeCostStatus = "all" | "unassigned"
export type EmployeeEditorMode = "create" | "edit"

export type PrototypeSearch = {
  variant: VariantKey
  page: Capability
  orgCompany: string
  positionCompany: string
  costCenterCompany: string
  employeeAdminCompany: string
  employeeAdminDepartment: string
  employeeCostCompany: string
  employeeCostCenter: string
  employeeCostStatus: EmployeeCostStatus
  employeeId: string
  editor: boolean
  editorCompany: string
  centerDraft: string
}

export type Company = {
  code: string
  name: string
}

export type CostCenter = {
  code: string
  name: string
  company: string
  path: string[]
}

export type Employee = {
  id: string
  name: string
  adminCompany: string
  department: string
  position: string
  status: "试用期" | "在职" | "离职"
  costCenterCode: string | null
}

export type UpdateSearch = (
  patch: Partial<PrototypeSearch>,
  options?: { replace?: boolean },
) => void

export type VariantProps = {
  search: PrototypeSearch
  employees: Employee[]
  updateSearch: UpdateSearch
  openEditor: (employeeId: string) => void
  closeEditor: () => void
  saveAssignment: () => void
  openEmployeeEditor: (mode: EmployeeEditorMode, employeeId?: string) => void
  openEmployeeDelete: (employeeId: string) => void
}

export const companies: Company[] = [
  { code: "YC", name: "远川科技" },
  { code: "XL", name: "星澜制造" },
  { code: "YF", name: "云帆服务" },
]

export const costCenters: CostCenter[] = [
  {
    code: "YC-FN",
    name: "职能中心",
    company: "远川科技",
    path: ["职能中心"],
  },
  {
    code: "YC-FN-01",
    name: "财务共享",
    company: "远川科技",
    path: ["职能中心", "财务共享"],
  },
  {
    code: "YC-FN-02",
    name: "人力共享",
    company: "远川科技",
    path: ["职能中心", "人力共享"],
  },
  {
    code: "YC-RD",
    name: "研发中心",
    company: "远川科技",
    path: ["研发中心"],
  },
  {
    code: "YC-RD-01",
    name: "平台研发",
    company: "远川科技",
    path: ["研发中心", "平台研发"],
  },
  {
    code: "YC-RD-02",
    name: "产品研发",
    company: "远川科技",
    path: ["研发中心", "产品研发"],
  },
  {
    code: "XL-MFG",
    name: "制造中心",
    company: "星澜制造",
    path: ["制造中心"],
  },
  {
    code: "XL-MFG-01",
    name: "一部",
    company: "星澜制造",
    path: ["制造中心", "一部"],
  },
  {
    code: "XL-MFG-02",
    name: "二部",
    company: "星澜制造",
    path: ["制造中心", "二部"],
  },
  {
    code: "XL-LOG",
    name: "物流中心",
    company: "星澜制造",
    path: ["物流中心"],
  },
  {
    code: "XL-LOG-01",
    name: "一部",
    company: "星澜制造",
    path: ["物流中心", "一部"],
  },
  {
    code: "YF-PRJ",
    name: "项目中心",
    company: "云帆服务",
    path: ["项目中心"],
  },
  {
    code: "YF-PRJ-01",
    name: "晨星项目",
    company: "云帆服务",
    path: ["项目中心", "晨星项目"],
  },
]

export const initialEmployees: Employee[] = [
  {
    id: "E-001",
    name: "林岚",
    adminCompany: "远川科技",
    department: "平台部",
    position: "前端工程师",
    status: "在职",
    costCenterCode: "XL-MFG-01",
  },
  {
    id: "E-002",
    name: "周澄",
    adminCompany: "远川科技",
    department: "平台部",
    position: "后端工程师",
    status: "试用期",
    costCenterCode: "YC-RD-01",
  },
  {
    id: "E-003",
    name: "沈禾",
    adminCompany: "星澜制造",
    department: "生产部",
    position: "生产主管",
    status: "在职",
    costCenterCode: "XL-LOG-01",
  },
  {
    id: "E-004",
    name: "许川",
    adminCompany: "星澜制造",
    department: "生产部",
    position: "设备工程师",
    status: "在职",
    costCenterCode: null,
  },
  {
    id: "E-005",
    name: "苏棠",
    adminCompany: "云帆服务",
    department: "项目一部",
    position: "项目顾问",
    status: "在职",
    costCenterCode: "YF-PRJ-01",
  },
  {
    id: "E-006",
    name: "陈默",
    adminCompany: "远川科技",
    department: "财务部",
    position: "会计",
    status: "离职",
    costCenterCode: null,
  },
]

export const departments = [
  { company: "远川科技", name: "平台部", children: ["前端组", "后端组"] },
  { company: "远川科技", name: "财务部", children: ["核算组"] },
  { company: "星澜制造", name: "生产部", children: ["生产一科", "设备科"] },
  { company: "云帆服务", name: "项目一部", children: ["交付组"] },
]

export const positions = [
  { company: "远川科技", code: "YC-FE", name: "前端工程师" },
  { company: "远川科技", code: "YC-BE", name: "后端工程师" },
  { company: "远川科技", code: "YC-AC", name: "会计" },
  { company: "星澜制造", code: "XL-PM", name: "生产主管" },
  { company: "星澜制造", code: "XL-EE", name: "设备工程师" },
  { company: "云帆服务", code: "YF-PC", name: "项目顾问" },
]

export const getCostCenter = (code: string | null | undefined) =>
  costCenters.find((center) => center.code === code)

export const getEmployee = (employees: Employee[], id: string) =>
  employees.find((employee) => employee.id === id)

export const filterEmployees = (
  employees: Employee[],
  search: Pick<
    PrototypeSearch,
    | "employeeAdminCompany"
    | "employeeAdminDepartment"
    | "employeeCostCompany"
    | "employeeCostCenter"
    | "employeeCostStatus"
  >,
) =>
  employees.filter((employee) => {
    if (
      search.employeeAdminCompany &&
      employee.adminCompany !== search.employeeAdminCompany
    ) {
      return false
    }
    if (search.employeeAdminDepartment) {
      const [company, ...path] = search.employeeAdminDepartment.split("/")
      if (
        employee.adminCompany !== company ||
        employee.department !== path.pop()
      ) {
        return false
      }
    }
    if (
      search.employeeCostCenter &&
      employee.costCenterCode !== search.employeeCostCenter
    ) {
      return false
    }
    if (search.employeeCostStatus === "unassigned" && employee.costCenterCode) {
      return false
    }
    if (search.employeeCostCompany) {
      const center = getCostCenter(employee.costCenterCode)
      if (center?.company !== search.employeeCostCompany) {
        return false
      }
    }
    return true
  })

export const centerPathLabel = (center: CostCenter) =>
  `${center.company} / ${center.path.join(" / ")}`

export const companyName = (value: string) => value || "全部公司"
