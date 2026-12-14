import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Plus } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import {
  type Control,
  type FieldPath,
  useForm,
  useWatch,
} from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmployeesService } from "@/client"
import { normalizedCodeLength } from "@/components/Administrative/companyCode"
import { getCompaniesQueryOptions } from "@/components/Administrative/companyQueries"
import { getDepartmentsQueryOptions } from "@/components/Administrative/departmentQueries"
import { getCostCenterPath } from "@/components/CostCenters/costCenterPaths"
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

import {
  getEmployeesQueryOptions,
  invalidateEmployeeQueries,
} from "./employeeQueries"

const UNSPECIFIED = "__unspecified__"
const NO_SUPERVISOR = "__no_supervisor__"
const UNASSIGNED = "__unassigned__"

function createFormSchema(t: (key: string) => string) {
  return z.object({
    code: z
      .string()
      .refine((value) => normalizedCodeLength(value) > 0, {
        message: t("employees.form.codeRequired"),
      })
      .refine((value) => normalizedCodeLength(value) <= 100, {
        message: t("employees.form.codeMaxLength"),
      }),
    name: z
      .string()
      .trim()
      .min(1, { message: t("employees.form.nameRequired") })
      .max(255, { message: t("employees.form.nameMaxLength") }),
    hireDate: z
      .string()
      .min(1, { message: t("employees.form.hireDateRequired") }),
    status: z.enum(["probation", "active"]),
    gender: z.string(),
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
    costCenterId: z.string(),
  })
}

type FormData = z.infer<ReturnType<typeof createFormSchema>>
type SelectFieldName = Exclude<
  FieldPath<FormData>,
  "code" | "name" | "hireDate"
>
type SelectOption = { value: string; label: string; disabled?: boolean }

function FormSelect({
  control,
  name,
  label,
  placeholder,
  testId,
  options,
  required = false,
  disabled = false,
  onValueChange,
}: {
  control: Control<FormData>
  name: SelectFieldName
  label: string
  placeholder: string
  testId: string
  options: SelectOption[]
  required?: boolean
  disabled?: boolean
  onValueChange?: (value: string) => void
}) {
  return (
    <FormField
      control={control}
      name={name}
      render={({ field }) => (
        <FormItem>
          <FormLabel>
            {label} {required && <span className="text-destructive">*</span>}
          </FormLabel>
          <Select
            value={field.value}
            onValueChange={(value) => {
              field.onChange(value)
              onValueChange?.(value)
            }}
            disabled={disabled}
          >
            <FormControl>
              <SelectTrigger
                className="w-full"
                aria-label={label}
                data-testid={testId}
              >
                <SelectValue placeholder={placeholder} />
              </SelectTrigger>
            </FormControl>
            <SelectContent>
              {options.map((option) => (
                <SelectItem
                  key={option.value}
                  value={option.value}
                  disabled={option.disabled}
                >
                  {option.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <FormMessage />
        </FormItem>
      )}
    />
  )
}

export default function AddEmployee() {
  const [isOpen, setIsOpen] = useState(false)
  const [costCompanyId, setCostCompanyId] = useState("")
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t, i18n } = useTranslation()
  const formSchema = createFormSchema(t)
  const defaultValues: FormData = {
    code: "",
    name: "",
    hireDate: "",
    status: "probation",
    gender: UNSPECIFIED,
    companyId: "",
    departmentId: "",
    positionId: "",
    supervisorId: NO_SUPERVISOR,
    costCenterId: UNASSIGNED,
  }
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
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
    ...getEmployeesQueryOptions(),
    enabled: isOpen,
  })
  const costCentersQuery = useQuery({
    ...getCostCentersQueryOptions(costCompanyId),
    enabled: isOpen && Boolean(costCompanyId),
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
    mutationFn: (data: FormData) =>
      EmployeesService.onboardEmployee({
        body: {
          code: data.code,
          name: data.name,
          hire_date: data.hireDate,
          status: data.status,
          gender:
            data.gender === "male" || data.gender === "female"
              ? data.gender
              : null,
          company_id: data.companyId,
          department_id: data.departmentId,
          position_id: data.positionId,
          supervisor_id:
            data.supervisorId === NO_SUPERVISOR ? null : data.supervisorId,
          cost_center_id:
            data.costCenterId === UNASSIGNED ? null : data.costCenterId,
        },
      }),
    onSuccess: async () => {
      await invalidateEmployeeQueries(queryClient)
      showSuccessToast(t("employees.add.toast"), {
        testId: "employee-created-toast",
      })
      form.reset(defaultValues)
      setCostCompanyId("")
      setIsOpen(false)
    },
    onError: handleError.bind(showErrorToast),
  })

  const onOpenChange = (open: boolean) => {
    setIsOpen(open)
    if (open) {
      form.reset(defaultValues)
      setCostCompanyId("")
    }
  }

  const companies = companiesQuery.data?.data ?? []
  const departments = departmentsQuery.data?.data ?? []
  const positions = positionsQuery.data?.data ?? []
  const costCenters = costCentersQuery.data?.data ?? []
  const costCenterById = new Map(
    costCenters.map((center) => [center.id, center]),
  )
  const supervisorOptions = (employeesQuery.data?.data ?? [])
    .filter(
      (employee) =>
        employee.company.id === companyId && employee.status !== "terminated",
    )
    .map((employee) => ({
      value: employee.id,
      label: `${employee.code} · ${employee.name}`,
    }))

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DialogTrigger asChild>
        <Button data-testid="add-employee">
          <Plus className="mr-2" />
          {t("employees.add.title")}
        </Button>
      </DialogTrigger>
      <DialogContent className="max-h-[calc(100vh-2rem)] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{t("employees.add.title")}</DialogTitle>
          <DialogDescription>
            {t("employees.add.description")}
          </DialogDescription>
        </DialogHeader>
        <Form {...form}>
          <form onSubmit={form.handleSubmit((data) => mutation.mutate(data))}>
            <div className="grid gap-4 py-4 md:grid-cols-2">
              <FormField
                control={form.control}
                name="code"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>
                      {t("employees.form.codeLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        data-testid="employee-code-input"
                        aria-label={t("employees.form.codeLabel")}
                        placeholder={t("employees.form.codePlaceholder")}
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
                      {t("employees.form.nameLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        data-testid="employee-name-input"
                        aria-label={t("employees.form.nameLabel")}
                        placeholder={t("employees.form.namePlaceholder")}
                      />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="hireDate"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>
                      {t("employees.form.hireDateLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        type="date"
                        data-testid="employee-hire-date-input"
                        aria-label={t("employees.form.hireDateLabel")}
                      />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormSelect
                control={form.control}
                name="status"
                required
                label={t("employees.form.statusLabel")}
                placeholder={t("employees.form.statusPlaceholder")}
                testId="employee-status"
                options={[
                  {
                    value: "probation",
                    label: t("employees.status.probation"),
                  },
                  { value: "active", label: t("employees.status.active") },
                ]}
              />
              <FormSelect
                control={form.control}
                name="gender"
                label={t("employees.form.genderLabel")}
                placeholder={t("employees.form.genderPlaceholder")}
                testId="employee-gender"
                options={[
                  {
                    value: UNSPECIFIED,
                    label: t("employees.gender.unspecified"),
                  },
                  { value: "male", label: t("employees.gender.male") },
                  { value: "female", label: t("employees.gender.female") },
                ]}
              />
              <FormSelect
                control={form.control}
                name="companyId"
                required
                label={t("employees.form.companyLabel")}
                placeholder={t("employees.form.companyPlaceholder")}
                testId="employee-company"
                onValueChange={() => {
                  form.setValue("departmentId", "")
                  form.setValue("positionId", "")
                  form.setValue("supervisorId", NO_SUPERVISOR)
                }}
                options={companies.map((company) => ({
                  value: company.id,
                  label: `${company.code} · ${company.name}${
                    company.is_active
                      ? ""
                      : ` (${t("administrative.inactive")})`
                  }`,
                  disabled: !company.is_active,
                }))}
              />
              <FormSelect
                control={form.control}
                name="departmentId"
                required
                disabled={!companyId || departmentsQuery.isPending}
                label={t("employees.form.departmentLabel")}
                placeholder={t("employees.form.departmentPlaceholder")}
                testId="employee-department"
                options={departments.map((department) => ({
                  value: department.id,
                  label: `${department.code} · ${department.name}${
                    department.is_active
                      ? ""
                      : ` (${t("administrative.inactive")})`
                  }`,
                  disabled: !department.is_active,
                }))}
              />
              <FormSelect
                control={form.control}
                name="positionId"
                required
                disabled={!companyId || positionsQuery.isPending}
                label={t("employees.form.positionLabel")}
                placeholder={t("employees.form.positionPlaceholder")}
                testId="employee-position"
                options={positions.map((position) => ({
                  value: position.id,
                  label: `${position.code} · ${position.name}${
                    position.is_active
                      ? ""
                      : ` (${t("administrative.inactive")})`
                  }`,
                  disabled: !position.is_active,
                }))}
              />
              <FormSelect
                control={form.control}
                name="supervisorId"
                disabled={!companyId || employeesQuery.isPending}
                label={t("employees.form.supervisorLabel")}
                placeholder={t("employees.form.supervisorPlaceholder")}
                testId="employee-supervisor"
                options={[
                  {
                    value: NO_SUPERVISOR,
                    label: t("employees.form.noSupervisor"),
                  },
                  ...supervisorOptions,
                ]}
              />
              <div className="space-y-2">
                <label className="text-sm font-medium" htmlFor="cost-company">
                  {t("employees.form.costCompanyLabel")}
                </label>
                <Select
                  value={costCompanyId}
                  onValueChange={(value) => {
                    setCostCompanyId(value)
                    form.setValue("costCenterId", UNASSIGNED)
                  }}
                >
                  <SelectTrigger
                    id="cost-company"
                    className="w-full"
                    aria-label={t("employees.form.costCompanyLabel")}
                    data-testid="employee-cost-company"
                  >
                    <SelectValue
                      placeholder={t("employees.form.costCompanyPlaceholder")}
                    />
                  </SelectTrigger>
                  <SelectContent>
                    {companies.map((company) => (
                      <SelectItem
                        key={company.id}
                        value={company.id}
                        disabled={!company.is_active}
                      >
                        {company.code} · {company.name}
                        {company.is_active
                          ? ""
                          : ` (${t("administrative.inactive")})`}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <FormSelect
                control={form.control}
                name="costCenterId"
                disabled={!costCompanyId || costCentersQuery.isPending}
                label={t("employees.form.costCenterLabel")}
                placeholder={t("employees.form.costCenterPlaceholder")}
                testId="employee-cost-center"
                options={[
                  { value: UNASSIGNED, label: t("employees.unassigned") },
                  ...costCenters.map((center) => ({
                    value: center.id,
                    label: `${getCostCenterPath(center, costCenterById)} (${t(
                      center.is_active
                        ? "administrative.active"
                        : "administrative.inactive",
                    )})`,
                    disabled: !center.is_active,
                  })),
                ]}
              />
            </div>
            <p className="text-sm text-muted-foreground">
              {t("employees.form.costHint")}
            </p>
            <DialogFooter className="mt-4">
              <DialogClose asChild>
                <Button
                  type="button"
                  variant="outline"
                  data-testid="cancel-create-employee"
                  disabled={mutation.isPending}
                >
                  {t("employees.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="save-employee"
                loading={mutation.isPending}
              >
                {t("employees.form.save")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
