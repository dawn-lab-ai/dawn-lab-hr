import type { QueryClient } from "@tanstack/react-query"

export function invalidateCompanyQueries(
  queryClient: QueryClient,
  companyId: string,
) {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: ["companies"] }),
    queryClient.invalidateQueries({ queryKey: ["company", companyId] }),
  ])
}
