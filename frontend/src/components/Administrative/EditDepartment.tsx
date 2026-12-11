import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Pencil } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { AdministrativeService, type DepartmentPublic } from "@/client"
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

import { invalidateDepartmentQueries } from "./departmentQueries"

interface EditDepartmentProps {
  department: DepartmentPublic
  onClose: () => void
}

export default function EditDepartment({
  department,
  onClose,
}: EditDepartmentProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const formSchema = z.object({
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
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    defaultValues: {
      name: department.name,
      sortOrder: String(department.sort_order),
    },
  })

  const mutation = useMutation({
    mutationFn: (data: FormData) =>
      AdministrativeService.updateDepartment({
        path: { department_id: department.id },
        body: {
          name: data.name,
          sort_order: Number(data.sortOrder),
          version: department.version,
        },
      }),
    onSuccess: async () => {
      await invalidateDepartmentQueries(
        queryClient,
        department.company_id,
        department.id,
      )
      showSuccessToast(t("administrative.departments.edit.toast"), {
        testId: "department-updated-toast",
      })
      setIsOpen(false)
      onClose()
    },
    onError: async (error) => {
      await invalidateDepartmentQueries(
        queryClient,
        department.company_id,
        department.id,
      )
      handleError.call(showErrorToast, error)
    },
  })

  const onOpenChange = (open: boolean) => {
    setIsOpen(open)
    if (open) {
      form.reset({
        name: department.name,
        sortOrder: String(department.sort_order),
      })
    } else {
      onClose()
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="edit-department"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Pencil />
        {t("administrative.departments.edit.title")}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>
            {t("administrative.departments.edit.title")}
          </DialogTitle>
          <DialogDescription>
            {t("administrative.departments.edit.description")}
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
                      {t("administrative.departments.form.nameLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        data-testid="edit-department-name-input"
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
                        data-testid="edit-department-sort-order-input"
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
                  data-testid="cancel-edit-department"
                  disabled={mutation.isPending}
                >
                  {t("administrative.departments.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="save-edit-department"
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
