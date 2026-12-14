import { useTranslation } from "react-i18next"

import type { EmployeeStatus } from "@/client"
import { Badge } from "@/components/ui/badge"

export default function EmployeeStatusBadge({
  status,
}: {
  status: EmployeeStatus
}) {
  const { t } = useTranslation()
  return (
    <Badge variant={status === "active" ? "default" : "secondary"}>
      {t(`employees.status.${status}`)}
    </Badge>
  )
}
