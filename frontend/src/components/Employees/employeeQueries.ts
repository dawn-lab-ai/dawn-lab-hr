import type { QueryClient } from "@tanstack/react-query"

import { EmployeesService } from "@/client"

export function getEmployeesQueryOptions() {
  return {
    queryKey: ["employees"],
    queryFn: async () => (await EmployeesService.readEmployees()).data,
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
