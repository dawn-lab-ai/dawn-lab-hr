import type { QueryClient } from "@tanstack/react-query"

import { CostCentersService } from "@/client"

export function getCostCentersQueryOptions(companyId: string) {
  return {
    queryKey: ["cost-centers", companyId],
    queryFn: async () =>
      (
        await CostCentersService.readCostCenters({
          query: { company_id: companyId },
        })
      ).data,
  }
}

export function invalidateCostCenterQueries(
  queryClient: QueryClient,
  companyId: string,
  costCenterId?: string,
) {
  const invalidations = [
    queryClient.invalidateQueries({ queryKey: ["cost-centers", companyId] }),
  ]
  if (costCenterId) {
    invalidations.push(
      queryClient.invalidateQueries({
        queryKey: ["cost-center", costCenterId],
      }),
    )
  }
  return Promise.all(invalidations)
}
