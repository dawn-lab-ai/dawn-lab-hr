import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Plus } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import {
  AdministrativeService,
  type CompanyPublic,
  type DepartmentPublic,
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

import { normalizedCodeLength } from "./companyCode"
import { invalidateDepartmentQueries } from "./departmentQueries"

interface AddDepartmentProps {
  company: CompanyPublic
  parent?: DepartmentPublic
}

export default function AddDepartment({ company, parent }: AddDepartmentProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const title = parent
    ? t("administrative.departments.add.childTitle")
    : t("administrative.departments.add.rootTitle")

  const formSchema = z.object({
    code: z
      .string()
      .refine((value) => normalizedCodeLength(value) > 0, {
        message: t("administrative.departments.form.codeRequired"),
      })
      .refine((value) => normalizedCodeLength(value) <= 100, {
        message: t("administrative.departments.form.codeMaxLength"),
      }),
    name: z
      .string()
      .trim()
      .min(1, {
        message: t("administrative.departments.form.nameRequired"),
      })
      .max(255, {
        message: t("administrative.departments.form.nameMaxLength"),
      }),
    sortOrder: z
      .string()
      .trim()
      .min(1, {
        message: t("administrative.departments.form.sortOrderRequired"),
      })
      .refine(
        (value) => /^-?\d+$/.test(value) && Number.isSafeInteger(Number(value)),
        { message: t("administrative.departments.form.sortOrderInvalid") },
      ),
  })
  type FormData = z.infer<typeof formSchema>
  const defaultValues = { code: "", name: "", sortOrder: "0" }
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    defaultValues,
  })

  const mutation = useMutation({
    mutationFn: (data: FormData) =>
      AdministrativeService.createDepartment({
        body: {
          company_id: company.id,
          parent_id: parent?.id ?? null,
          code: data.code,
          name: data.name,
          sort_order: Number(data.sortOrder),
        },
      }),
    onSuccess: async () => {
      await invalidateDepartmentQueries(queryClient, company.id)
      showSuccessToast(t("administrative.departments.add.toast"), {
        testId: "department-created-toast",
      })
      form.reset(defaultValues)
      setIsOpen(false)
    },
    onError: async (error) => {
      await invalidateDepartmentQueries(queryClient, company.id)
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
              ? t("administrative.departments.add.inactiveParentHint")
              : !company.is_active
                ? t("administrative.departments.add.inactiveCompanyHint")
                : title
          }
          aria-label={title}
          data-testid={parent ? "add-child-department" : "add-root-department"}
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
              ? t("administrative.departments.add.childDescription", {
                  code: parent.code,
                  name: parent.name,
                })
              : t("administrative.departments.add.rootDescription", {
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
                      {t("administrative.departments.form.codeLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        data-testid="department-code-input"
                        aria-label={t(
                          "administrative.departments.form.codeLabel",
                        )}
                        placeholder={t(
                          "administrative.departments.form.codePlaceholder",
                        )}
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
                      {t("administrative.departments.form.nameLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        data-testid="department-name-input"
                        aria-label={t(
                          "administrative.departments.form.nameLabel",
                        )}
                        placeholder={t(
                          "administrative.departments.form.namePlaceholder",
                        )}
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
                      {t("administrative.departments.form.sortOrderLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        type="number"
                        step={1}
                        data-testid="department-sort-order-input"
                        aria-label={t(
                          "administrative.departments.form.sortOrderLabel",
                        )}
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
                  data-testid="cancel-create-department"
                  disabled={mutation.isPending}
                >
                  {t("administrative.departments.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="save-department"
                loading={mutation.isPending}
              >
                {t("administrative.departments.form.save")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
