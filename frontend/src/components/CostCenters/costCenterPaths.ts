import type { CostCenterPublic } from "@/client"

type CostCenterPathNode = { code: string; name: string }

export function formatCostCenterPath(path: readonly CostCenterPathNode[]) {
  return path.map((node) => `${node.code} · ${node.name}`).join(" / ")
}

export function getCostCenterPath(
  costCenter: CostCenterPublic,
  byId: Map<string, CostCenterPublic>,
) {
  const path: CostCenterPathNode[] = []
  const visited = new Set<string>()
  let current: CostCenterPublic | undefined = costCenter
  while (current && !visited.has(current.id)) {
    visited.add(current.id)
    path.unshift({ code: current.code, name: current.name })
    current = current.parent_id ? byId.get(current.parent_id) : undefined
  }
  return formatCostCenterPath(path)
}
