import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Pencil } from "lucide-react"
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
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import { LoadingButton } from "@/components/ui/loading-button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

import { invalidateCompanyQueries } from "./companyQueries"

interface EditCompanyProps {
  company: CompanyPublic
  onClose: () => void
}

export default function EditCompany({ company, onClose }: EditCompanyProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const formSchema = z.object({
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
    defaultValues: { name: company.name },
  })

  const mutation = useMutation({
    mutationFn: (data: FormData) =>
      AdministrativeService.updateCompany({
        path: { company_id: company.id },
        body: { name: data.name, version: company.version },
      }),
    onSuccess: async () => {
      await invalidateCompanyQueries(queryClient, company.id)
      showSuccessToast(t("administrative.edit.toast"), {
        testId: "company-updated-toast",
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
      form.reset({ name: company.name })
    } else {
      onClose()
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="edit-company"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Pencil />
        {t("administrative.edit.title")}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t("administrative.edit.title")}</DialogTitle>
          <DialogDescription>
            {t("administrative.edit.description")}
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
                      {t("administrative.form.nameLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        data-testid="edit-company-name-input"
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
                  data-testid="cancel-edit-company"
                  disabled={mutation.isPending}
                >
                  {t("administrative.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="save-edit-company"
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
