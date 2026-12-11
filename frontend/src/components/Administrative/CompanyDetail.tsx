import { useQuery } from "@tanstack/react-query"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { AdministrativeService, type CompanyPublic } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"

import CompanyActionsMenu from "./CompanyActionsMenu"

export default function CompanyDetail({ company }: { company: CompanyPublic }) {
  const [isOpen, setIsOpen] = useState(false)
  const { t } = useTranslation()
  const { data } = useQuery({
    queryKey: ["company", company.id],
    queryFn: async () =>
      (
        await AdministrativeService.readCompany({
          path: { company_id: company.id },
        })
      ).data,
    enabled: isOpen,
    initialData: company,
  })
  const currentCompany = data ?? company

  return (
    <Dialog open={isOpen} onOpenChange={setIsOpen}>
      <DialogTrigger asChild>
        <Button
          variant="link"
          className="h-auto p-0 font-medium"
          data-testid="company-code-cell"
          aria-label={`${t("administrative.detail.view")}: ${company.code}`}
        >
          {company.code}
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-md" data-testid="company-detail">
        <DialogHeader>
          <div className="flex items-start justify-between gap-4">
            <div>
              <DialogTitle>{t("administrative.detail.title")}</DialogTitle>
              <DialogDescription>
                {t("administrative.detail.description")}
              </DialogDescription>
            </div>
            <CompanyActionsMenu
              company={currentCompany}
              onCompanyDeleted={() => setIsOpen(false)}
            />
          </div>
        </DialogHeader>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-3 py-4 text-sm">
          <dt className="text-muted-foreground">
            {t("administrative.form.codeLabel")}
          </dt>
          <dd data-testid="company-detail-code">{currentCompany.code}</dd>
          <dt className="text-muted-foreground">
            {t("administrative.form.nameLabel")}
          </dt>
          <dd data-testid="company-detail-name">{currentCompany.name}</dd>
          <dt className="text-muted-foreground">
            {t("administrative.columnStatus")}
          </dt>
          <dd>
            <Badge variant={currentCompany.is_active ? "default" : "secondary"}>
              {currentCompany.is_active
                ? t("administrative.active")
                : t("administrative.inactive")}
            </Badge>
          </dd>
          <dt className="text-muted-foreground">
            {t("administrative.detail.identityLabel")}
          </dt>
          <dd className="break-all font-mono text-xs">{currentCompany.id}</dd>
          <dt className="text-muted-foreground">
            {t("administrative.detail.versionLabel")}
          </dt>
          <dd data-testid="company-detail-version">{currentCompany.version}</dd>
        </dl>
        <DialogFooter>
          <DialogClose asChild>
            <Button
              type="button"
              variant="outline"
              data-testid="close-company-detail"
            >
              {t("common.close")}
            </Button>
          </DialogClose>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
