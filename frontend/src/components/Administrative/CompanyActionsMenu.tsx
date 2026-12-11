import { EllipsisVertical } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import type { CompanyPublic } from "@/client"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

import CompanyStatusAction from "./CompanyStatusAction"
import CorrectCompanyCode from "./CorrectCompanyCode"
import DeleteCompany from "./DeleteCompany"
import EditCompany from "./EditCompany"

export default function CompanyActionsMenu({
  company,
  onCompanyDeleted,
}: {
  company: CompanyPublic
  onCompanyDeleted?: () => void
}) {
  const [open, setOpen] = useState(false)
  const { t } = useTranslation()

  return (
    <DropdownMenu open={open} onOpenChange={setOpen}>
      <DropdownMenuTrigger asChild>
        <Button
          aria-label={t("administrative.menuLabel")}
          data-testid="company-actions"
          variant="ghost"
          size="icon"
        >
          <EllipsisVertical />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <EditCompany company={company} onClose={() => setOpen(false)} />
        <CorrectCompanyCode company={company} onClose={() => setOpen(false)} />
        <CompanyStatusAction company={company} onClose={() => setOpen(false)} />
        <DeleteCompany
          company={company}
          onClose={() => setOpen(false)}
          onDeleted={onCompanyDeleted}
        />
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
