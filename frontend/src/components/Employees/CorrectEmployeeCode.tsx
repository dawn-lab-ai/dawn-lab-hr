import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Hash } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { type EmployeePublic, EmployeesService } from "@/client"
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

import { invalidateEmployeeQueries } from "./employeeQueries"

function createFormSchema(t: (key: string) => string) {
  return z.object({
    code: z
      .string()
      .trim()
      .min(1, { message: t("employees.form.codeRequired") })
      .max(100, { message: t("employees.form.codeMaxLength") }),
  })
}

type FormData = z.infer<ReturnType<typeof createFormSchema>>

function formValues(employee: EmployeePublic): FormData {
  return { code: employee.code }
}

interface CorrectEmployeeCodeProps {
  employee: EmployeePublic
  onClose: () => void
}

export default function CorrectEmployeeCode({
  employee,
  onClose,
}: CorrectEmployeeCodeProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [snapshot, setSnapshot] = useState(employee)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const form = useForm<FormData>({
    resolver: zodResolver(createFormSchema(t)),
    mode: "onSubmit",
    defaultValues: formValues(employee),
  })

  const mutation = useMutation({
    mutationFn: (data: FormData) =>
      EmployeesService.correctEmployeeCode({
        path: { employee_id: snapshot.id },
        body: { code: data.code, version: snapshot.version },
      }),
    onSuccess: async (response) => {
      setSnapshot(response.data)
      await invalidateEmployeeQueries(queryClient, snapshot.id)
      showSuccessToast(t("employees.correctCode.toast"), {
        testId: "employee-code-corrected-toast",
      })
      setIsOpen(false)
      onClose()
    },
    onError: async (error) => {
      await invalidateEmployeeQueries(queryClient, snapshot.id)
      handleError.call(showErrorToast, error)
    },
  })

  const onOpenChange = (open: boolean) => {
    setIsOpen(open)
    if (open) {
      setSnapshot(employee)
      form.reset(formValues(employee))
    } else {
      onClose()
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="correct-employee-code"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Hash />
        {t("employees.correctCode.title")}
      </DropdownMenuItem>
      <DialogContent
        className="sm:max-w-md"
        data-testid="correct-employee-code-dialog"
      >
        <DialogHeader>
          <DialogTitle>{t("employees.correctCode.title")}</DialogTitle>
          <DialogDescription>
            {t("employees.correctCode.description", {
              code: snapshot.code,
              name: snapshot.name,
            })}
          </DialogDescription>
        </DialogHeader>
        <Form {...form}>
          <form
            noValidate
            onSubmit={form.handleSubmit((data) => mutation.mutate(data))}
          >
            <FormField
              control={form.control}
              name="code"
              render={({ field }) => (
                <FormItem className="py-4">
                  <FormLabel>
                    {t("employees.form.codeLabel")}{" "}
                    <span className="text-destructive">*</span>
                  </FormLabel>
                  <FormControl>
                    <Input
                      {...field}
                      required
                      maxLength={100}
                      placeholder={t("employees.form.codePlaceholder")}
                      data-testid="correct-employee-code-input"
                      aria-label={t("employees.form.codeLabel")}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <p
              className="text-sm text-muted-foreground"
              data-testid="correct-code-preservation-hint"
            >
              {t("employees.correctCode.hint")}
            </p>
            <DialogFooter className="mt-4">
              <DialogClose asChild>
                <Button
                  type="button"
                  variant="outline"
                  data-testid="cancel-correct-employee-code"
                  disabled={mutation.isPending}
                >
                  {t("employees.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="correct-employee-code-submit"
                loading={mutation.isPending}
              >
                {t("employees.correctCode.submit")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
