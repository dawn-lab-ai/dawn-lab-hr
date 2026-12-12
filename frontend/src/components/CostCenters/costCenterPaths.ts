import type { CostCenterPublic } from "@/client"

export function getCostCenterPath(
  costCenter: CostCenterPublic,
  byId: Map<string, CostCenterPublic>,
) {
  const labels: string[] = []
  const visited = new Set<string>()
  let current: CostCenterPublic | undefined = costCenter
  while (current && !visited.has(current.id)) {
    visited.add(current.id)
    labels.unshift(`${current.code} · ${current.name}`)
    current = current.parent_id ? byId.get(current.parent_id) : undefined
  }
  return labels.join(" / ")
}
