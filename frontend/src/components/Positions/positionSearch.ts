import { z } from "zod"

const positionSearchSchema = z.object({
  company: z.uuid().optional().catch(undefined),
})

export function validatePositionSearch(search: Record<string, unknown>) {
  return positionSearchSchema.parse(search)
}
