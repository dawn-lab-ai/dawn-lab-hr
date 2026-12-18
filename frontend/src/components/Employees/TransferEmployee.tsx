import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeftRight } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { type FieldPath, useForm, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { type EmployeePublic, EmployeesService } from "@/client"
import { getCompaniesQueryOptions } from "@/components/Administrative/companyQueries"
import { getDepartmentsQueryOptions } from "@/components/Administrative/departmentQueries"
import { getPositionsQueryOptions } from "@/components/Positions/positionQueries"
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
import { Form } from "@/components/ui/form"
import { LoadingButton } from "@/components/ui/loading-button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

import { EmployeeFormSelect, NO_SUPERVISOR } from "./EmployeeFormControls"
import {
  getEmployeeOptionsQueryOptions,
  invalidateEmployeeQueries,
} from "./employeeQueries"

function createFormSchema(t: (key: string) => string) {
  return z.object({
    companyId: z
      .string()
      .min(1, { message: t("employees.form.companyRequired") }),
    departmentId: z
      .string()
      .min(1, { message: t("employees.form.departmentRequired") }),
    positionId: z
      .string()
      .min(1, { message: t("employees.form.positionRequired") }),
    supervisorId: z.string(),
  })
}

type FormData = z.infer<ReturnType<typeof createFormSchema>>

const defaultValues: FormData = {
  companyId: "",
  departmentId: "",
  positionId: "",
  supervisorId: NO_SUPERVISOR,
}

interface TransferEmployeeProps {
  employee: EmployeePublic
  onClose: () => void
}

export default function TransferEmployee({
  employee,
  onClose,
}: TransferEmployeeProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [snapshot, setSnapshot] = useState(employee)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t, i18n } = useTranslation()
  const form = useForm<FormData>({
    resolver: zodResolver(createFormSchema(t)),
    mode: "onBlur",
    defaultValues,
  })
  const companyId = useWatch({ control: form.control, name: "companyId" })
  const companiesQuery = useQuery({
    ...getCompaniesQueryOptions(),
    enabled: isOpen,
  })
  const departmentsQuery = useQuery({
    ...getDepartmentsQueryOptions(companyId),
    enabled: isOpen && Boolean(companyId),
  })
  const positionsQuery = useQuery({
    ...getPositionsQueryOptions(companyId),
    enabled: isOpen && Boolean(companyId),
  })
  const employeesQuery = useQuery({
    ...getEmployeeOptionsQueryOptions(),
    enabled: isOpen,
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

  const invalidateCurrentOptions = () =>
    Promise.all([
      invalidateEmployeeQueries(queryClient, snapshot.id),
      queryClient.invalidateQueries({ queryKey: ["companies"] }),
      queryClient.invalidateQueries({
        queryKey: ["departments", snapshot.company.id],
      }),
      queryClient.invalidateQueries({
        queryKey: ["positions", snapshot.company.id],
      }),
      queryClient.invalidateQueries({ queryKey: ["departments", companyId] }),
      queryClient.invalidateQueries({ queryKey: ["positions", companyId] }),
    ])

  const mutation = useMutation({
    mutationFn: (data: FormData) =>
      EmployeesService.transferEmployee({
        path: { employee_id: snapshot.id },
        body: {
          company_id: data.companyId,
          department_id: data.departmentId,
          position_id: data.positionId,
          supervisor_id:
            data.supervisorId === NO_SUPERVISOR ? null : data.supervisorId,
          version: snapshot.version,
        },
      }),
    onSuccess: async (response) => {
      setSnapshot(response.data)
      await invalidateCurrentOptions()
      showSuccessToast(t("employees.transfer.toast"), {
        testId: "employee-transferred-toast",
      })
      setIsOpen(false)
      onClose()
    },
    onError: async (error) => {
      await invalidateCurrentOptions()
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

  const companies = (companiesQuery.data?.data ?? []).filter(
    (company) => company.is_active && company.id !== snapshot.company.id,
  )
  const departments = (departmentsQuery.data?.data ?? []).filter(
    (department) => department.is_active,
  )
  const positions = (positionsQuery.data?.data ?? []).filter(
    (position) => position.is_active,
  )
  const supervisors = (employeesQuery.data?.data ?? []).filter(
    (candidate) =>
      candidate.id !== snapshot.id &&
      candidate.company.id === companyId &&
      candidate.status !== "terminated",
  )

  if (employee.status === "terminated") return null

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="transfer-employee"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <ArrowLeftRight />
        {t("employees.transfer.title")}
      </DropdownMenuItem>
      <DialogContent
        className="max-h-[calc(100vh-2rem)] overflow-y-auto sm:max-w-2xl"
        data-testid="transfer-employee-dialog"
      >
        <DialogHeader>
          <DialogTitle>{t("employees.transfer.title")}</DialogTitle>
          <DialogDescription>
            {t("employees.transfer.description", {
              code: snapshot.code,
              name: snapshot.name,
            })}
          </DialogDescription>
        </DialogHeader>
        <div className="rounded-md border p-3 text-sm">
          <span className="text-muted-foreground">
            {t("employees.transfer.currentCompany")}
          </span>
          <p data-testid="transfer-current-company">
            {snapshot.company.code} · {snapshot.company.name}
          </p>
        </div>
        <Form {...form}>
          <form onSubmit={form.handleSubmit((data) => mutation.mutate(data))}>
            <div className="grid gap-4 py-4 md:grid-cols-2">
              <EmployeeFormSelect
                control={form.control}
                name="companyId"
                required
                disabled={companiesQuery.isPending}
                label={t("employees.transfer.targetCompany")}
                placeholder={t("employees.form.companyPlaceholder")}
                testId="transfer-company"
                onValueChange={() => {
                  form.setValue("departmentId", "")
                  form.setValue("positionId", "")
                  form.setValue("supervisorId", NO_SUPERVISOR)
                }}
                options={companies.map((company) => ({
                  value: company.id,
                  label: `${company.code} · ${company.name}`,
                }))}
              />
              <EmployeeFormSelect
                control={form.control}
                name="departmentId"
                required
                disabled={!companyId || departmentsQuery.isPending}
                label={t("employees.form.departmentLabel")}
                placeholder={t("employees.form.departmentPlaceholder")}
                testId="transfer-department"
                options={departments.map((department) => ({
                  value: department.id,
                  label: `${department.code} · ${department.name}`,
                }))}
              />
              <EmployeeFormSelect
                control={form.control}
                name="positionId"
                required
                disabled={!companyId || positionsQuery.isPending}
                label={t("employees.form.positionLabel")}
                placeholder={t("employees.form.positionPlaceholder")}
                testId="transfer-position"
                options={positions.map((position) => ({
                  value: position.id,
                  label: `${position.code} · ${position.name}`,
                }))}
              />
              <EmployeeFormSelect
                control={form.control}
                name="supervisorId"
                disabled={!companyId || employeesQuery.isPending}
                label={t("employees.form.supervisorLabel")}
                placeholder={t("employees.form.supervisorPlaceholder")}
                testId="transfer-supervisor"
                options={[
                  {
                    value: NO_SUPERVISOR,
                    label: t("employees.transfer.explicitNoSupervisor"),
                  },
                  ...supervisors.map((supervisor) => ({
                    value: supervisor.id,
                    label: `${supervisor.code} · ${supervisor.name}`,
                  })),
                ]}
              />
            </div>
            <p
              className="text-sm text-muted-foreground"
              data-testid="transfer-preservation-hint"
            >
              {t("employees.transfer.preservationHint")}
            </p>
            <DialogFooter className="mt-4">
              <DialogClose asChild>
                <Button
                  type="button"
                  variant="outline"
                  data-testid="cancel-transfer-employee"
                  disabled={mutation.isPending}
                >
                  {t("employees.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="transfer-employee-submit"
                loading={mutation.isPending}
              >
                {t("employees.transfer.submit")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
