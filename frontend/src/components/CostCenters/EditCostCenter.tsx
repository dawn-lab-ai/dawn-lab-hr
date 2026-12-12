import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Pencil } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { type CostCenterPublic, CostCentersService } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { DropdownMenuItem } from "@/components/ui/dropdown-menu"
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

import { invalidateCostCenterQueries } from "./costCenterQueries"

interface EditCostCenterProps {
  costCenter: CostCenterPublic
  onClose: () => void
}

export default function EditCostCenter({
  costCenter,
  onClose,
}: EditCostCenterProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const formSchema = z.object({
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
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    defaultValues: {
      name: costCenter.name,
      note: costCenter.note ?? "",
      sortOrder: String(costCenter.sort_order),
    },
  })

  const mutation = useMutation({
    mutationFn: (data: FormData) =>
      CostCentersService.updateCostCenter({
        path: { cost_center_id: costCenter.id },
        body: {
          name: data.name,
          note: data.note || null,
          sort_order: Number(data.sortOrder),
          version: costCenter.version,
        },
      }),
    onSuccess: async () => {
      await invalidateCostCenterQueries(
        queryClient,
        costCenter.company_id,
        costCenter.id,
      )
      showSuccessToast(t("costCenters.edit.toast"), {
        testId: "cost-center-updated-toast",
      })
      setIsOpen(false)
      onClose()
    },
    onError: async (error) => {
      await invalidateCostCenterQueries(
        queryClient,
        costCenter.company_id,
        costCenter.id,
      )
      handleError.call(showErrorToast, error)
    },
  })

  const onOpenChange = (open: boolean) => {
    setIsOpen(open)
    if (open) {
      form.reset({
        name: costCenter.name,
        note: costCenter.note ?? "",
        sortOrder: String(costCenter.sort_order),
      })
    } else {
      onClose()
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="edit-cost-center"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Pencil />
        {t("costCenters.edit.title")}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t("costCenters.edit.title")}</DialogTitle>
          <DialogDescription>
            {t("costCenters.edit.description")}
          </DialogDescription>
        </DialogHeader>
        <Form {...form}>
          <form onSubmit={form.handleSubmit((data) => mutation.mutate(data))}>
            <div className="grid gap-4 py-4">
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
                        data-testid="edit-cost-center-name-input"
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
                        data-testid="edit-cost-center-note-input"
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
                        data-testid="edit-cost-center-sort-order-input"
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
                  data-testid="cancel-edit-cost-center"
                  disabled={mutation.isPending}
                >
                  {t("costCenters.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="save-edit-cost-center"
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
