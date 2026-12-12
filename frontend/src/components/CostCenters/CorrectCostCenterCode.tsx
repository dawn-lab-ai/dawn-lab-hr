import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Hash } from "lucide-react"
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
  FormDescription,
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

interface CorrectCostCenterCodeProps {
  costCenter: CostCenterPublic
  onClose: () => void
}

export default function CorrectCostCenterCode({
  costCenter,
  onClose,
}: CorrectCostCenterCodeProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const formSchema = z.object({
    code: z
      .string()
      .refine((value) => normalizedCodeLength(value) > 0, {
        message: t("costCenters.form.codeRequired"),
      })
      .refine((value) => normalizedCodeLength(value) <= 100, {
        message: t("costCenters.form.codeMaxLength"),
      }),
  })
  type FormData = z.infer<typeof formSchema>
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    defaultValues: { code: costCenter.code },
  })

  const mutation = useMutation({
    mutationFn: (data: FormData) =>
      CostCentersService.correctCostCenterCode({
        path: { cost_center_id: costCenter.id },
        body: { code: data.code, version: costCenter.version },
      }),
    onSuccess: async () => {
      await invalidateCostCenterQueries(
        queryClient,
        costCenter.company_id,
        costCenter.id,
      )
      showSuccessToast(t("costCenters.correctCode.toast"), {
        testId: "cost-center-code-corrected-toast",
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
      form.reset({ code: costCenter.code })
    } else {
      onClose()
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="correct-cost-center-code"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Hash />
        {t("costCenters.correctCode.title")}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t("costCenters.correctCode.title")}</DialogTitle>
          <DialogDescription>
            {t("costCenters.correctCode.description")}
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
                        data-testid="cost-center-code-correction-input"
                        aria-label={t("costCenters.form.codeLabel")}
                        placeholder={t("costCenters.form.codePlaceholder")}
                      />
                    </FormControl>
                    <FormDescription>
                      {t("costCenters.correctCode.fieldDescription")}
                    </FormDescription>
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
                  data-testid="cancel-correct-cost-center-code"
                  disabled={mutation.isPending}
                >
                  {t("costCenters.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="save-cost-center-code"
                loading={mutation.isPending}
              >
                {t("costCenters.correctCode.confirm")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
