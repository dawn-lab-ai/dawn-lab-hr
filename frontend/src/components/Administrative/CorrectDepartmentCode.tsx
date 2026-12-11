import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Hash } from "lucide-react"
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
import { invalidateDepartmentQueries } from "./departmentQueries"

interface CorrectDepartmentCodeProps {
  department: DepartmentPublic
  onClose: () => void
}

export default function CorrectDepartmentCode({
  department,
  onClose,
}: CorrectDepartmentCodeProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const formSchema = z.object({
    code: z
      .string()
      .refine((value) => normalizedCodeLength(value) > 0, {
        message: t("administrative.departments.form.codeRequired"),
      })
      .refine((value) => normalizedCodeLength(value) <= 100, {
        message: t("administrative.departments.form.codeMaxLength"),
      }),
  })
  type FormData = z.infer<typeof formSchema>
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    defaultValues: { code: department.code },
  })

  const mutation = useMutation({
    mutationFn: (data: FormData) =>
      AdministrativeService.correctDepartmentCode({
        path: { department_id: department.id },
        body: { code: data.code, version: department.version },
      }),
    onSuccess: async () => {
      await invalidateDepartmentQueries(
        queryClient,
        department.company_id,
        department.id,
      )
      showSuccessToast(t("administrative.departments.correctCode.toast"), {
        testId: "department-code-corrected-toast",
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
      form.reset({ code: department.code })
    } else {
      onClose()
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="correct-department-code"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Hash />
        {t("administrative.departments.correctCode.title")}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>
            {t("administrative.departments.correctCode.title")}
          </DialogTitle>
          <DialogDescription>
            {t("administrative.departments.correctCode.description")}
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
                        data-testid="department-code-correction-input"
                        aria-label={t(
                          "administrative.departments.form.codeLabel",
                        )}
                        placeholder={t(
                          "administrative.departments.form.codePlaceholder",
                        )}
                      />
                    </FormControl>
                    <FormDescription>
                      {t(
                        "administrative.departments.correctCode.fieldDescription",
                      )}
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
                  data-testid="cancel-correct-department-code"
                  disabled={mutation.isPending}
                >
                  {t("administrative.departments.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="save-department-code"
                loading={mutation.isPending}
              >
                {t("administrative.departments.correctCode.confirm")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
