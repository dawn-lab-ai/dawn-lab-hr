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

export function invalidateEmployeeQueries(queryClient: QueryClient) {
  return queryClient.invalidateQueries({ queryKey: ["employees"] })
}
