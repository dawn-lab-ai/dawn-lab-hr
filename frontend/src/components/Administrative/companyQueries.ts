import type { QueryClient } from "@tanstack/react-query"

import { AdministrativeService } from "@/client"

export function getCompaniesQueryOptions() {
  return {
    queryKey: ["companies"],
    queryFn: async () => (await AdministrativeService.readCompanies()).data,
  }
}

export function invalidateCompanyQueries(
  queryClient: QueryClient,
  companyId: string,
) {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: ["companies"] }),
    queryClient.invalidateQueries({ queryKey: ["company", companyId] }),
  ])
}
