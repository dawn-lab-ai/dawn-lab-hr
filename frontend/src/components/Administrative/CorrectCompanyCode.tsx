import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Hash } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { AdministrativeService, type CompanyPublic } from "@/client"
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

import { normalizedCodeLength } from "./companyCode"
import { invalidateCompanyQueries } from "./companyQueries"

interface CorrectCompanyCodeProps {
  company: CompanyPublic
  onClose: () => void
}

export default function CorrectCompanyCode({
  company,
  onClose,
}: CorrectCompanyCodeProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const formSchema = z.object({
    code: z
      .string()
      .refine((value) => normalizedCodeLength(value) > 0, {
        message: t("administrative.form.codeRequired"),
      })
      .refine((value) => normalizedCodeLength(value) <= 100, {
        message: t("administrative.form.codeMaxLength"),
      }),
  })
  type FormData = z.infer<typeof formSchema>
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    defaultValues: { code: company.code },
  })

  const mutation = useMutation({
    mutationFn: (data: FormData) =>
      AdministrativeService.correctCompanyCode({
        path: { company_id: company.id },
        body: { code: data.code, version: company.version },
      }),
    onSuccess: async () => {
      await invalidateCompanyQueries(queryClient, company.id)
      showSuccessToast(t("administrative.correctCode.toast"), {
        testId: "company-code-corrected-toast",
      })
      setIsOpen(false)
      onClose()
    },
    onError: async (error) => {
      await invalidateCompanyQueries(queryClient, company.id)
      handleError.call(showErrorToast, error)
    },
  })

  const onOpenChange = (open: boolean) => {
    setIsOpen(open)
    if (open) {
      form.reset({ code: company.code })
    } else {
      onClose()
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="correct-company-code"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Hash />
        {t("administrative.correctCode.title")}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t("administrative.correctCode.title")}</DialogTitle>
          <DialogDescription>
            {t("administrative.correctCode.description")}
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
                      {t("administrative.form.codeLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        data-testid="company-code-correction-input"
                        aria-label={t("administrative.form.codeLabel")}
                        placeholder={t("administrative.form.codePlaceholder")}
                      />
                    </FormControl>
                    <FormDescription>
                      {t("administrative.correctCode.fieldDescription")}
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
                  data-testid="cancel-correct-company-code"
                  disabled={mutation.isPending}
                >
                  {t("administrative.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="save-company-code"
                loading={mutation.isPending}
              >
                {t("administrative.correctCode.confirm")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
