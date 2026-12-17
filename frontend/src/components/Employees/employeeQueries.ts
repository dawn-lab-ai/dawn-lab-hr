import type { QueryClient } from "@tanstack/react-query"

import { EmployeesService } from "@/client"

import { type EmployeeSearch, normalizeEmployeeSearch } from "./employeeSearch"

export function getEmployeesQueryOptions(search: EmployeeSearch) {
  const normalized = normalizeEmployeeSearch(search)
  return {
    queryKey: ["employees", normalized],
    queryFn: async () =>
      (
        await EmployeesService.readEmployees({
          query: {
            company_id: normalized.company,
            cost_company_id: normalized.costCompany,
            department_id: normalized.department,
            department_scope: normalized.departmentScope,
            cost_center_id: normalized.costCenter,
            cost_center_scope: normalized.costCenterScope,
            skip: (normalized.page - 1) * normalized.pageSize,
            limit: normalized.pageSize,
            sort_by: normalized.sortBy,
            sort_order: normalized.sortOrder,
          },
        })
      ).data,
  }
}

export function getEmployeeOptionsQueryOptions() {
  return {
    queryKey: ["employees", "options"],
    queryFn: async () => {
      const first = (await EmployeesService.readEmployees()).data
      const data = [...first.data]
      while (data.length < first.count) {
        const next = (
          await EmployeesService.readEmployees({
            query: { skip: data.length, limit: 100 },
          })
        ).data
        if (next.data.length === 0) break
        data.push(...next.data)
      }
      return { data, count: first.count }
    },
  }
}

export function getEmployeeQueryOptions(employeeId: string) {
  return {
    queryKey: ["employee", employeeId],
    queryFn: async () =>
      (
        await EmployeesService.readEmployee({
          path: { employee_id: employeeId },
        })
      ).data,
  }
}

export function invalidateEmployeeQueries(
  queryClient: QueryClient,
  employeeId?: string,
) {
  const invalidations = [
    queryClient.invalidateQueries({ queryKey: ["employees"] }),
  ]
  if (employeeId) {
    invalidations.push(
      queryClient.invalidateQueries({ queryKey: ["employee", employeeId] }),
    )
  }
  return Promise.all(invalidations)
}
