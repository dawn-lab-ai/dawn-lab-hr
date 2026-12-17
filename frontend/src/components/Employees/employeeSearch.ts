import { z } from "zod"

const employeeSearchSchema = z.object({
  company: z.uuid().optional().catch(undefined),
  costCompany: z.uuid().optional().catch(undefined),
  department: z.uuid().optional().catch(undefined),
  departmentScope: z.enum(["subtree", "current"]).optional().catch(undefined),
  costCenter: z.uuid().optional().catch(undefined),
  costCenterScope: z.enum(["subtree", "current"]).optional().catch(undefined),
  page: z.coerce.number().int().min(1).optional().catch(undefined),
  pageSize: z.coerce
    .number()
    .int()
    .refine((value) => [5, 10, 25, 50].includes(value))
    .optional()
    .catch(undefined),
  sortBy: z.literal("code").optional().catch(undefined),
  sortOrder: z.enum(["asc", "desc"]).optional().catch(undefined),
})

export type EmployeeSearch = z.infer<typeof employeeSearchSchema>

export function validateEmployeeSearch(search: Record<string, unknown>) {
  return employeeSearchSchema.parse(search)
}

export function normalizeEmployeeSearch(search: EmployeeSearch) {
  return {
    company: search.company,
    costCompany: search.costCompany,
    department: search.department,
    departmentScope: search.departmentScope ?? ("subtree" as const),
    costCenter: search.costCenter,
    costCenterScope: search.costCenterScope ?? ("subtree" as const),
    page: search.page ?? 1,
    pageSize: search.pageSize ?? 10,
    sortBy: search.sortBy ?? ("code" as const),
    sortOrder: search.sortOrder ?? ("asc" as const),
  }
}
