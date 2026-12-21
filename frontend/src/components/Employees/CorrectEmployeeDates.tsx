import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { CalendarDays } from "lucide-react"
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
    hireDate: z
      .string()
      .min(1, { message: t("employees.form.hireDateRequired") }),
    // Only required in the submit handler when the snapshot is terminated;
    // a working employee never carries a termination date.
    terminationDate: z.string(),
  })
}

type FormData = z.infer<ReturnType<typeof createFormSchema>>

function formValues(employee: EmployeePublic): FormData {
  return {
    hireDate: employee.hire_date,
    terminationDate: employee.termination_date ?? "",
  }
}

interface CorrectEmployeeDatesProps {
  employee: EmployeePublic
  onClose: () => void
}

export default function CorrectEmployeeDates({
  employee,
  onClose,
}: CorrectEmployeeDatesProps) {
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
    mutationFn: (data: FormData) => {
      const body: {
        hire_date: string
        termination_date?: string
        version: number
      } = {
        hire_date: data.hireDate,
        version: snapshot.version,
      }
      if (snapshot.status === "terminated") {
        body.termination_date = data.terminationDate
      }
      return EmployeesService.correctEmployeeDates({
        path: { employee_id: snapshot.id },
        body,
      })
    },
    onSuccess: async (response) => {
      setSnapshot(response.data)
      await invalidateEmployeeQueries(queryClient, snapshot.id)
      showSuccessToast(t("employees.correctDates.toast"), {
        testId: "employee-dates-corrected-toast",
      })
      setIsOpen(false)
      onClose()
    },
    onError: async (error) => {
      await invalidateEmployeeQueries(queryClient, snapshot.id)
      handleError.call(showErrorToast, error)
    },
  })

  const onSubmit = form.handleSubmit((data) => {
    if (snapshot.status === "terminated" && data.terminationDate === "") {
      form.setError("terminationDate", {
        message: t("employees.terminate.dateRequired"),
      })
      return
    }
    mutation.mutate(data)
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
        data-testid="correct-employee-dates"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <CalendarDays />
        {t("employees.correctDates.title")}
      </DropdownMenuItem>
      <DialogContent
        className="sm:max-w-md"
        data-testid="correct-employee-dates-dialog"
      >
        <DialogHeader>
          <DialogTitle>{t("employees.correctDates.title")}</DialogTitle>
          <DialogDescription>
            {t("employees.correctDates.description", {
              code: snapshot.code,
              name: snapshot.name,
            })}
          </DialogDescription>
        </DialogHeader>
        <Form {...form}>
          <form noValidate onSubmit={onSubmit}>
            <FormField
              control={form.control}
              name="hireDate"
              render={({ field }) => (
                <FormItem className="py-2">
                  <FormLabel>
                    {t("employees.form.hireDateLabel")}{" "}
                    <span className="text-destructive">*</span>
                  </FormLabel>
                  <FormControl>
                    <Input
                      {...field}
                      required
                      type="date"
                      max={new Date().toISOString().slice(0, 10)}
                      data-testid="correct-employee-hire-date-input"
                      aria-label={t("employees.form.hireDateLabel")}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            {snapshot.status === "terminated" && (
              <FormField
                control={form.control}
                name="terminationDate"
                render={({ field }) => (
                  <FormItem className="py-2">
                    <FormLabel>
                      {t("employees.terminate.dateLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        type="date"
                        min={form.watch("hireDate") || undefined}
                        max={new Date().toISOString().slice(0, 10)}
                        data-testid="correct-employee-termination-date-input"
                        aria-label={t("employees.terminate.dateLabel")}
                      />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
            )}
            <p
              className="text-sm text-muted-foreground"
              data-testid="correct-dates-preservation-hint"
            >
              {t("employees.correctDates.hint")}
            </p>
            <DialogFooter className="mt-4">
              <DialogClose asChild>
                <Button
                  type="button"
                  variant="outline"
                  data-testid="cancel-correct-employee-dates"
                  disabled={mutation.isPending}
                >
                  {t("employees.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="correct-employee-dates-submit"
                loading={mutation.isPending}
              >
                {t("employees.correctDates.submit")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
