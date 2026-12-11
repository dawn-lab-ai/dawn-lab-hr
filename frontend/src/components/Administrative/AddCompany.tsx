import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Plus } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { type FieldPath, useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { AdministrativeService, type CompanyCreate } from "@/client"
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

import { normalizedCodeLength } from "./companyCode"

export default function AddCompany() {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t, i18n } = useTranslation()

  const formSchema = z.object({
    code: z
      .string()
      .refine((value) => normalizedCodeLength(value) > 0, {
        message: t("administrative.form.codeRequired"),
      })
      .refine((value) => normalizedCodeLength(value) <= 100, {
        message: t("administrative.form.codeMaxLength"),
      }),
    name: z
      .string()
      .trim()
      .min(1, { message: t("administrative.form.nameRequired") })
      .max(255, { message: t("administrative.form.nameMaxLength") }),
  })
  type FormData = z.infer<typeof formSchema>

  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    defaultValues: { code: "", name: "" },
  })

  const language = i18n.language
  const previousLanguage = useRef(language)
  const errorFields = Object.keys(
    form.formState.errors,
  ) as FieldPath<FormData>[]
  useEffect(() => {
    if (previousLanguage.current === language) return
    previousLanguage.current = language
    if (errorFields.length) void form.trigger(errorFields)
  }, [errorFields, form.trigger, language])

  const mutation = useMutation({
    mutationFn: (data: CompanyCreate) =>
      AdministrativeService.createCompany({ body: data }),
    onSuccess: async () => {
      showSuccessToast(t("administrative.add.toast"), {
        testId: "company-created-toast",
      })
      form.reset()
      setIsOpen(false)
      await queryClient.invalidateQueries({ queryKey: ["companies"] })
    },
    onError: handleError.bind(showErrorToast),
  })

  const onSubmit = (data: FormData) => mutation.mutate(data)

  return (
    <Dialog open={isOpen} onOpenChange={setIsOpen}>
      <DialogTrigger asChild>
        <Button data-testid="add-company">
          <Plus className="mr-2" />
          {t("administrative.add.title")}
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t("administrative.add.title")}</DialogTitle>
          <DialogDescription>
            {t("administrative.add.description")}
          </DialogDescription>
        </DialogHeader>
        <Form {...form}>
          <form onSubmit={form.handleSubmit(onSubmit)}>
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
                        data-testid="company-code-input"
                        aria-label={t("administrative.form.codeLabel")}
                        placeholder={t("administrative.form.codePlaceholder")}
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
                      {t("administrative.form.nameLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        data-testid="company-name-input"
                        aria-label={t("administrative.form.nameLabel")}
                        placeholder={t("administrative.form.namePlaceholder")}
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
                  data-testid="cancel-create-company"
                  disabled={mutation.isPending}
                >
                  {t("administrative.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="save-company"
                loading={mutation.isPending}
              >
                {t("administrative.form.save")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
