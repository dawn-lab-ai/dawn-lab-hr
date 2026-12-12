import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Plus } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import {
  type CompanyPublic,
  type CostCenterPublic,
  CostCentersService,
} from "@/client"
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
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import { LoadingButton } from "@/components/ui/loading-button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

import { normalizedCodeLength } from "../Administrative/companyCode"
import { invalidateCostCenterQueries } from "./costCenterQueries"

interface AddCostCenterProps {
  company: CompanyPublic
  parent?: CostCenterPublic
}

export default function AddCostCenter({ company, parent }: AddCostCenterProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const title = parent
    ? t("costCenters.add.childTitle")
    : t("costCenters.add.rootTitle")

  const formSchema = z.object({
    code: z
      .string()
      .refine((value) => normalizedCodeLength(value) > 0, {
        message: t("costCenters.form.codeRequired"),
      })
      .refine((value) => normalizedCodeLength(value) <= 100, {
        message: t("costCenters.form.codeMaxLength"),
      }),
    name: z
      .string()
      .trim()
      .min(1, {
        message: t("costCenters.form.nameRequired"),
      })
      .max(255, {
        message: t("costCenters.form.nameMaxLength"),
      }),
    note: z.string().max(2000, {
      message: t("costCenters.form.noteMaxLength"),
    }),
    sortOrder: z
      .string()
      .trim()
      .min(1, {
        message: t("costCenters.form.sortOrderRequired"),
      })
      .refine(
        (value) => /^-?\d+$/.test(value) && Number.isSafeInteger(Number(value)),
        { message: t("costCenters.form.sortOrderInvalid") },
      ),
  })
  type FormData = z.infer<typeof formSchema>
  const defaultValues = { code: "", name: "", note: "", sortOrder: "0" }
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    defaultValues,
  })

  const mutation = useMutation({
    mutationFn: (data: FormData) =>
      CostCentersService.createCostCenter({
        body: {
          company_id: company.id,
          parent_id: parent?.id ?? null,
          code: data.code,
          name: data.name,
          note: data.note || null,
          sort_order: Number(data.sortOrder),
        },
      }),
    onSuccess: async () => {
      await invalidateCostCenterQueries(queryClient, company.id)
      showSuccessToast(t("costCenters.add.toast"), {
        testId: "cost-center-created-toast",
      })
      form.reset(defaultValues)
      setIsOpen(false)
    },
    onError: async (error) => {
      await invalidateCostCenterQueries(queryClient, company.id)
      handleError.call(showErrorToast, error)
    },
  })

  const onOpenChange = (open: boolean) => {
    setIsOpen(open)
    if (open) form.reset(defaultValues)
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DialogTrigger asChild>
        <Button
          variant={parent ? "outline" : "default"}
          size={parent ? "icon" : "default"}
          disabled={!company.is_active || (parent ? !parent.is_active : false)}
          title={
            parent && !parent.is_active
              ? t("costCenters.add.inactiveParentHint")
              : !company.is_active
                ? t("costCenters.add.inactiveCompanyHint")
                : title
          }
          aria-label={title}
          data-testid={
            parent ? "add-child-cost-center" : "add-root-cost-center"
          }
        >
          <Plus className={parent ? undefined : "mr-2"} />
          {!parent && title}
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>
            {parent
              ? t("costCenters.add.childDescription", {
                  code: parent.code,
                  name: parent.name,
                })
              : t("costCenters.add.rootDescription", {
                  code: company.code,
                  name: company.name,
                })}
          </DialogDescription>
        </DialogHeader>
        <Form {...form}>
          <form onSubmit={form.handleSubmit((data) => mutation.mutate(data))}>
            <div className="grid gap-4 py-4">
              <FormField
                control={form.control}
                name="code"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>
                      {t("costCenters.form.codeLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        data-testid="cost-center-code-input"
                        aria-label={t("costCenters.form.codeLabel")}
                        placeholder={t("costCenters.form.codePlaceholder")}
                      />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="name"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>
                      {t("costCenters.form.nameLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        data-testid="cost-center-name-input"
                        aria-label={t("costCenters.form.nameLabel")}
                        placeholder={t("costCenters.form.namePlaceholder")}
                      />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="note"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>{t("costCenters.form.noteLabel")}</FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        data-testid="cost-center-note-input"
                        aria-label={t("costCenters.form.noteLabel")}
                        placeholder={t("costCenters.form.notePlaceholder")}
                      />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="sortOrder"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>
                      {t("costCenters.form.sortOrderLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        type="number"
                        step={1}
                        data-testid="cost-center-sort-order-input"
                        aria-label={t("costCenters.form.sortOrderLabel")}
                      />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
            </div>
            <DialogFooter>
              <DialogClose asChild>
                <Button
                  type="button"
                  variant="outline"
                  data-testid="cancel-create-cost-center"
                  disabled={mutation.isPending}
                >
                  {t("costCenters.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="save-cost-center"
                loading={mutation.isPending}
              >
                {t("costCenters.form.save")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
