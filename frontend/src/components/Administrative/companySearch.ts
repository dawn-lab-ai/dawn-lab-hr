import { z } from "zod"

const administrativeSearchSchema = z.object({
  company: z.uuid().optional().catch(undefined),
})

export function validateAdministrativeSearch(search: Record<string, unknown>) {
  return administrativeSearchSchema.parse(search)
}
