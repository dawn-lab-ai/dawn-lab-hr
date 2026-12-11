import type { QueryClient } from "@tanstack/react-query"

import { AdministrativeService } from "@/client"

export function getDepartmentsQueryOptions(companyId: string) {
  return {
    queryKey: ["departments", companyId],
    queryFn: async () =>
      (
        await AdministrativeService.readDepartments({
          query: { company_id: companyId },
        })
      ).data,
  }
}

export function invalidateDepartmentQueries(
  queryClient: QueryClient,
  companyId: string,
  departmentId?: string,
) {
  const invalidations = [
    queryClient.invalidateQueries({ queryKey: ["departments", companyId] }),
  ]
  if (departmentId) {
    invalidations.push(
      queryClient.invalidateQueries({ queryKey: ["department", departmentId] }),
    )
  }
  return Promise.all(invalidations)
}
