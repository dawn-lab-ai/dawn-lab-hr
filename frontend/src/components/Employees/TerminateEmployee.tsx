import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { UserMinus } from "lucide-react"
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
    terminationDate: z
      .string()
      .min(1, { message: t("employees.terminate.dateRequired") }),
  })
}

type FormData = z.infer<ReturnType<typeof createFormSchema>>

const defaultValues: FormData = { terminationDate: "" }

interface TerminateEmployeeProps {
  employee: EmployeePublic
  onClose: () => void
}

export default function TerminateEmployee({
  employee,
  onClose,
}: TerminateEmployeeProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [snapshot, setSnapshot] = useState(employee)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const form = useForm<FormData>({
    resolver: zodResolver(createFormSchema(t)),
    mode: "onSubmit",
    defaultValues,
  })

  const mutation = useMutation({
    mutationFn: (data: FormData) =>
      EmployeesService.terminateEmployee({
        path: { employee_id: snapshot.id },
        body: {
          termination_date: data.terminationDate,
          version: snapshot.version,
        },
      }),
    onSuccess: async (response) => {
      setSnapshot(response.data)
      await invalidateEmployeeQueries(queryClient, snapshot.id)
      showSuccessToast(t("employees.terminate.toast"), {
        testId: "employee-terminated-toast",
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
      form.reset(defaultValues)
    } else {
      onClose()
    }
  }

  if (employee.status === "terminated") return null

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="terminate-employee"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <UserMinus />
        {t("employees.terminate.title")}
      </DropdownMenuItem>
      <DialogContent
        className="sm:max-w-md"
        data-testid="terminate-employee-dialog"
      >
        <DialogHeader>
          <DialogTitle>{t("employees.terminate.title")}</DialogTitle>
          <DialogDescription>
            {t("employees.terminate.description", {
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
              name="terminationDate"
              render={({ field }) => (
                <FormItem className="py-4">
                  <FormLabel>
                    {t("employees.terminate.dateLabel")}{" "}
                    <span className="text-destructive">*</span>
                  </FormLabel>
                  <FormControl>
                    <Input
                      {...field}
                      required
                      type="date"
                      min={snapshot.hire_date}
                      max={new Date().toISOString().slice(0, 10)}
                      data-testid="employee-termination-date-input"
                      aria-label={t("employees.terminate.dateLabel")}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <p
              className="text-sm text-muted-foreground"
              data-testid="termination-preservation-hint"
            >
              {t("employees.terminate.hint")}
            </p>
            <DialogFooter className="mt-4">
              <DialogClose asChild>
                <Button
                  type="button"
                  variant="outline"
                  data-testid="cancel-terminate-employee"
                  disabled={mutation.isPending}
                >
                  {t("employees.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                variant="destructive"
                data-testid="terminate-employee-submit"
                loading={mutation.isPending}
              >
                {t("employees.terminate.submit")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
