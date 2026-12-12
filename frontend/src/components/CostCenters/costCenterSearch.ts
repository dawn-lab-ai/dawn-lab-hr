import { z } from "zod"

const costCenterSearchSchema = z.object({
  company: z.uuid().optional().catch(undefined),
})

export function validateCostCenterSearch(search: Record<string, unknown>) {
  return costCenterSearchSchema.parse(search)
}
