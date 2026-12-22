import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { UserRoundPlus } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { type FieldPath, useForm, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import {
  type EmployeePublic,
  type EmployeeRehireCommand,
  EmployeesService,
} from "@/client"
import { getCompaniesQueryOptions } from "@/components/Administrative/companyQueries"
import { getDepartmentsQueryOptions } from "@/components/Administrative/departmentQueries"
import {
  formatCostCenterPath,
  getCostCenterPath,
} from "@/components/CostCenters/costCenterPaths"
import { getCostCentersQueryOptions } from "@/components/CostCenters/costCenterQueries"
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

import { EmployeeFormSelect, NO_SUPERVISOR } from "./EmployeeFormControls"
import {
  getEmployeeOptionsQueryOptions,
  invalidateEmployeeQueries,
} from "./employeeQueries"

const KEEP_COST = "keep"
const CHANGE_COST = "change"
const UNASSIGNED_COST = "unassigned"

function createFormSchema(t: (key: string) => string) {
  return z
    .object({
      status: z.enum(["probation", "active"]),
      hireDate: z
        .string()
        .min(1, { message: t("employees.rehire.hireDateRequired") }),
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
      costChoice: z
        .string()
        .min(1, { message: t("employees.rehire.costChoiceRequired") }),
      costCenterId: z.string(),
    })
    .superRefine((data, context) => {
      if (data.costChoice === CHANGE_COST && !data.costCenterId) {
        context.addIssue({
          code: z.ZodIssueCode.custom,
          path: ["costCenterId"],
          message: t("employees.rehire.costCenterRequired"),
        })
      }
    })
}

type FormData = z.infer<ReturnType<typeof createFormSchema>>

function formValues(): FormData {
  return {
    status: "probation",
    hireDate: "",
    companyId: "",
    departmentId: "",
    positionId: "",
    supervisorId: NO_SUPERVISOR,
    costChoice: "",
    costCenterId: "",
  }
}

interface RehireEmployeeProps {
  employee: EmployeePublic
  onClose: () => void
}

export default function RehireEmployee({
  employee,
  onClose,
}: RehireEmployeeProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [snapshot, setSnapshot] = useState(employee)
  const [costCompanyId, setCostCompanyId] = useState("")
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t, i18n } = useTranslation()
  const form = useForm<FormData>({
    resolver: zodResolver(createFormSchema(t)),
    mode: "onBlur",
    defaultValues: formValues(),
  })
  const companyId = useWatch({ control: form.control, name: "companyId" })
  const costChoice = useWatch({ control: form.control, name: "costChoice" })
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
  const costCentersQuery = useQuery({
    ...getCostCentersQueryOptions(costCompanyId),
    enabled: isOpen && costChoice === CHANGE_COST && Boolean(costCompanyId),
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
      queryClient.invalidateQueries({
        queryKey: ["cost-centers", costCompanyId],
      }),
    ])

  const mutation = useMutation({
    mutationFn: (data: FormData) => {
      const body: EmployeeRehireCommand = {
        status: data.status,
        hire_date: data.hireDate,
        company_id: data.companyId,
        department_id: data.departmentId,
        position_id: data.positionId,
        supervisor_id:
          data.supervisorId === NO_SUPERVISOR ? null : data.supervisorId,
        cost_assignment: data.costChoice as "keep" | "change" | "unassigned",
        cost_center_id:
          data.costChoice === CHANGE_COST ? data.costCenterId : null,
        version: snapshot.version,
      }
      return EmployeesService.rehireEmployee({
        path: { employee_id: snapshot.id },
        body,
      })
    },
    onSuccess: async (response) => {
      setSnapshot(response.data)
      await invalidateCurrentOptions()
      showSuccessToast(t("employees.rehire.toast"), {
        testId: "employee-rehired-toast",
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
      setCostCompanyId("")
      form.reset(formValues())
    } else {
      onClose()
    }
  }

  const companies = (companiesQuery.data?.data ?? []).filter(
    (company) => company.is_active,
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
  const costCenters = (costCentersQuery.data?.data ?? []).filter(
    (center) => center.is_active,
  )
  const costCenterById = new Map(
    costCenters.map((center) => [center.id, center]),
  )

  const keptCostCenter = snapshot.cost_center
  const keptCostCompany =
    companiesQuery.data?.data.find(
      (company) => company.id === keptCostCenter?.company_id,
    ) ?? null
  const keptCostAvailable =
    Boolean(keptCostCenter) &&
    Boolean(keptCostCompany?.is_active) &&
    Boolean(keptCostCenter?.is_active)

  if (employee.status !== "terminated") return null

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="rehire-employee"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <UserRoundPlus />
        {t("employees.rehire.title")}
      </DropdownMenuItem>
      <DialogContent
        className="max-h-[calc(100vh-2rem)] overflow-y-auto sm:max-w-2xl"
        data-testid="rehire-employee-dialog"
      >
        <DialogHeader>
          <DialogTitle>{t("employees.rehire.title")}</DialogTitle>
          <DialogDescription>
            {t("employees.rehire.description", {
              code: snapshot.code,
              name: snapshot.name,
            })}
          </DialogDescription>
        </DialogHeader>
        <div className="rounded-md border p-3 text-sm">
          <span className="text-muted-foreground">
            {t("employees.rehire.identityPreserved")}
          </span>
          <p data-testid="rehire-identity">
            {snapshot.code} · {snapshot.name}
          </p>
        </div>
        <Form {...form}>
          <form onSubmit={form.handleSubmit((data) => mutation.mutate(data))}>
            <div className="grid gap-4 py-4 md:grid-cols-2">
              <EmployeeFormSelect
                control={form.control}
                name="status"
                required
                label={t("employees.rehire.statusLabel")}
                placeholder={t("employees.rehire.statusPlaceholder")}
                testId="rehire-status"
                options={[
                  {
                    value: "probation",
                    label: t("employees.status.probation"),
                  },
                  { value: "active", label: t("employees.status.active") },
                ]}
              />
              <FormField
                control={form.control}
                name="hireDate"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>
                      {t("employees.rehire.hireDateLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        type="date"
                        min={snapshot.termination_date ?? undefined}
                        max={new Date().toISOString().slice(0, 10)}
                        data-testid="rehire-hire-date-input"
                        aria-label={t("employees.rehire.hireDateLabel")}
                      />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <EmployeeFormSelect
                control={form.control}
                name="companyId"
                required
                disabled={companiesQuery.isPending}
                label={t("employees.form.companyLabel")}
                placeholder={t("employees.form.companyPlaceholder")}
                testId="rehire-company"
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
                testId="rehire-department"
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
                testId="rehire-position"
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
                testId="rehire-supervisor"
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
              <EmployeeFormSelect
                control={form.control}
                name="costChoice"
                required
                label={t("employees.rehire.costChoiceLabel")}
                placeholder={t("employees.rehire.costChoicePlaceholder")}
                testId="rehire-cost-choice"
                onValueChange={(value) => {
                  form.setValue("costCenterId", "")
                  setCostCompanyId("")
                  if (value !== CHANGE_COST) {
                    form.clearErrors("costCenterId")
                  }
                }}
                options={[
                  { value: KEEP_COST, label: t("employees.rehire.keep") },
                  { value: CHANGE_COST, label: t("employees.rehire.change") },
                  {
                    value: UNASSIGNED_COST,
                    label: t("employees.rehire.unassigned"),
                  },
                ]}
              />
              {costChoice === KEEP_COST && (
                <div className="rounded-md border p-3 text-sm md:col-span-2">
                  <span className="text-muted-foreground">
                    {t("employees.rehire.keptCostLabel")}
                  </span>
                  <p data-testid="rehire-kept-cost">
                    {keptCostCenter
                      ? `${formatCostCenterPath(keptCostCenter.path)} (${t(
                          keptCostAvailable
                            ? "administrative.active"
                            : "administrative.inactive",
                        )})`
                      : t("employees.unassigned")}
                  </p>
                  {keptCostCenter && !keptCostAvailable && (
                    <p
                      className="text-destructive"
                      data-testid="rehire-kept-cost-unavailable"
                    >
                      {t("employees.rehire.keptCostUnavailable")}
                    </p>
                  )}
                </div>
              )}
              {costChoice === CHANGE_COST && (
                <>
                  <div className="space-y-2">
                    <label
                      className="text-sm font-medium"
                      htmlFor="rehire-cost-company"
                    >
                      {t("employees.form.costCompanyLabel")}
                    </label>
                    <Select
                      value={costCompanyId}
                      onValueChange={(value) => {
                        setCostCompanyId(value)
                        form.setValue("costCenterId", "")
                      }}
                    >
                      <SelectTrigger
                        id="rehire-cost-company"
                        className="w-full"
                        aria-label={t("employees.form.costCompanyLabel")}
                        data-testid="rehire-cost-company"
                      >
                        <SelectValue
                          placeholder={t(
                            "employees.form.costCompanyPlaceholder",
                          )}
                        />
                      </SelectTrigger>
                      <SelectContent>
                        {companies.map((company) => (
                          <SelectItem key={company.id} value={company.id}>
                            {company.code} · {company.name}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                  <EmployeeFormSelect
                    control={form.control}
                    name="costCenterId"
                    required
                    disabled={!costCompanyId || costCentersQuery.isPending}
                    label={t("employees.form.costCenterLabel")}
                    placeholder={t("employees.form.costCenterPlaceholder")}
                    testId="rehire-cost-center"
                    options={costCenters.map((center) => ({
                      value: center.id,
                      label: `${getCostCenterPath(center, costCenterById)} (${t(
                        "administrative.active",
                      )})`,
                    }))}
                  />
                </>
              )}
            </div>
            <p
              className="text-sm text-muted-foreground"
              data-testid="rehire-date-hint"
            >
              {t("employees.rehire.dateHint")}
            </p>
            <p
              className="text-sm text-muted-foreground"
              data-testid="rehire-preservation-hint"
            >
              {t("employees.rehire.preservationHint")}
            </p>
            <DialogFooter className="mt-4">
              <DialogClose asChild>
                <Button
                  type="button"
                  variant="outline"
                  data-testid="cancel-rehire-employee"
                  disabled={mutation.isPending}
                >
                  {t("employees.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="rehire-employee-submit"
                loading={mutation.isPending}
              >
                {t("employees.rehire.submit")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
