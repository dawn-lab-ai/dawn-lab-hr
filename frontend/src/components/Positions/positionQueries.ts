import type { QueryClient } from "@tanstack/react-query"

import { PositionsService } from "@/client"

export function getPositionsQueryOptions(companyId: string) {
  return {
    queryKey: ["positions", companyId],
    queryFn: async () =>
      (
        await PositionsService.readPositions({
          query: { company_id: companyId },
        })
      ).data,
  }
}

export function invalidatePositionQueries(
  queryClient: QueryClient,
  companyId: string,
  positionId?: string,
) {
  const invalidations = [
    queryClient.invalidateQueries({ queryKey: ["positions", companyId] }),
  ]
  if (positionId) {
    invalidations.push(
      queryClient.invalidateQueries({ queryKey: ["position", positionId] }),
    )
  }
  return Promise.all(invalidations)
}
