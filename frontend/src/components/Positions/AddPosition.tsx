import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Plus } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { type CompanyPublic, PositionsService } from "@/client"
import { normalizedCodeLength } from "@/components/Administrative/companyCode"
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

import { invalidatePositionQueries } from "./positionQueries"

export default function AddPosition({ company }: { company: CompanyPublic }) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const title = t("positions.add.title")
  const formSchema = z.object({
    code: z
      .string()
      .refine((value) => normalizedCodeLength(value) > 0, {
        message: t("positions.form.codeRequired"),
      })
      .refine((value) => normalizedCodeLength(value) <= 100, {
        message: t("positions.form.codeMaxLength"),
      }),
    name: z
      .string()
      .trim()
      .min(1, { message: t("positions.form.nameRequired") })
      .max(255, { message: t("positions.form.nameMaxLength") }),
  })
  type FormData = z.infer<typeof formSchema>
  const defaultValues = { code: "", name: "" }
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    defaultValues,
  })

  const mutation = useMutation({
    mutationFn: (data: FormData) =>
      PositionsService.createPosition({
        body: { company_id: company.id, code: data.code, name: data.name },
      }),
    onSuccess: async () => {
      await invalidatePositionQueries(queryClient, company.id)
      showSuccessToast(t("positions.add.toast"), {
        testId: "position-created-toast",
      })
      form.reset(defaultValues)
      setIsOpen(false)
    },
    onError: async (error) => {
      await invalidatePositionQueries(queryClient, company.id)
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
          disabled={!company.is_active}
          title={
            company.is_active ? title : t("positions.add.inactiveCompanyHint")
          }
          aria-label={title}
          data-testid="add-position"
        >
          <Plus className="mr-2" />
          {title}
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>
            {t("positions.add.description", {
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
                      {t("positions.form.codeLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        data-testid="position-code-input"
                        aria-label={t("positions.form.codeLabel")}
                        placeholder={t("positions.form.codePlaceholder")}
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
                      {t("positions.form.nameLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        data-testid="position-name-input"
                        aria-label={t("positions.form.nameLabel")}
                        placeholder={t("positions.form.namePlaceholder")}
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
                  data-testid="cancel-create-position"
                  disabled={mutation.isPending}
                >
                  {t("positions.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="save-position"
                loading={mutation.isPending}
              >
                {t("positions.form.save")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
