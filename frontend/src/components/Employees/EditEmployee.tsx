import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Pencil } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import {
  type EmployeePublic,
  type EmployeeSupervisorPublic,
  EmployeesService,
  type EmployeeUpdate,
} from "@/client"
import { getCompaniesQueryOptions } from "@/components/Administrative/companyQueries"
import { getDepartmentsQueryOptions } from "@/components/Administrative/departmentQueries"
import {
  formatCostCenterPath,
  getCostCenterPath,
} from "@/components/CostCenters/costCenterPaths"
import { getCostCentersQueryOptions } from "@/components/CostCenters/costCenterQueries"
import { getPositionsQueryOptions } from "@/components/Positions/positionQueries"
import { Badge } from "@/components/ui/badge"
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

import {
  EmployeeFormSelect,
  NO_SUPERVISOR,
  UNASSIGNED,
  UNSPECIFIED,
} from "./EmployeeFormControls"
import EmployeeStatusBadge from "./EmployeeStatusBadge"
import {
  getEmployeeOptionsQueryOptions,
  invalidateEmployeeQueries,
} from "./employeeQueries"

function createFormSchema(t: (key: string) => string) {
  return z.object({
    name: z
      .string()
      .trim()
      .min(1, { message: t("employees.form.nameRequired") })
      .max(255, { message: t("employees.form.nameMaxLength") }),
    gender: z.string(),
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

function formValues(employee: EmployeePublic): FormData {
  return {
    name: employee.name,
    gender: employee.gender ?? UNSPECIFIED,
    departmentId: employee.department.id,
    positionId: employee.position.id,
    supervisorId: employee.supervisor?.id ?? NO_SUPERVISOR,
    costCenterId: employee.cost_center?.id ?? UNASSIGNED,
  }
}

function uniqueById<T extends { id: string }>(items: T[]) {
  return [...new Map(items.map((item) => [item.id, item])).values()]
}

function FrozenAssignment({
  label,
  value,
  testId,
}: {
  label: string
  value: string
  testId: string
}) {
  return (
    <div className="space-y-2">
      <span className="text-sm font-medium">{label}</span>
      <p
        className="rounded-md border bg-muted/50 px-3 py-2 text-sm"
        data-testid={testId}
      >
        {value}
      </p>
    </div>
  )
}

function FrozenAssignments({
  employee,
  costCompany,
}: {
  employee: EmployeePublic
  costCompany: { code: string; name: string } | undefined
}) {
  const { t } = useTranslation()
  return (
    <>
      <FrozenAssignment
        label={t("employees.form.departmentLabel")}
        value={`${employee.department.code} · ${employee.department.name}`}
        testId="edit-employee-frozen-department"
      />
      <FrozenAssignment
        label={t("employees.form.positionLabel")}
        value={`${employee.position.code} · ${employee.position.name}`}
        testId="edit-employee-frozen-position"
      />
      <FrozenAssignment
        label={t("employees.form.supervisorLabel")}
        value={
          employee.supervisor
            ? `${employee.supervisor.code} · ${employee.supervisor.name}`
            : t("employees.form.noSupervisor")
        }
        testId="edit-employee-frozen-supervisor"
      />
      <FrozenAssignment
        label={t("employees.form.costCompanyLabel")}
        value={
          costCompany
            ? `${costCompany.code} · ${costCompany.name}`
            : (employee.cost_center?.company_id ?? t("employees.unassigned"))
        }
        testId="edit-employee-frozen-cost-company"
      />
      <FrozenAssignment
        label={t("employees.form.costCenterLabel")}
        value={
          employee.cost_center
            ? formatCostCenterPath(employee.cost_center.path)
            : t("employees.unassigned")
        }
        testId="edit-employee-frozen-cost-center"
      />
    </>
  )
}

interface EditEmployeeProps {
  employee: EmployeePublic
  onClose: () => void
}

export default function EditEmployee({ employee, onClose }: EditEmployeeProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [snapshot, setSnapshot] = useState(employee)
  const [costCompanyId, setCostCompanyId] = useState(
    employee.cost_center?.company_id ?? "",
  )
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const form = useForm<FormData>({
    resolver: zodResolver(createFormSchema(t)),
    mode: "onBlur",
    defaultValues: formValues(employee),
  })

  const companiesQuery = useQuery({
    ...getCompaniesQueryOptions(),
    enabled: isOpen,
  })
  const departmentsQuery = useQuery({
    ...getDepartmentsQueryOptions(snapshot.company.id),
    enabled: isOpen,
  })
  const positionsQuery = useQuery({
    ...getPositionsQueryOptions(snapshot.company.id),
    enabled: isOpen,
  })
  const employeesQuery = useQuery({
    ...getEmployeeOptionsQueryOptions(),
    enabled: isOpen,
  })
  const costCentersQuery = useQuery({
    ...getCostCentersQueryOptions(costCompanyId),
    enabled: isOpen && Boolean(costCompanyId),
  })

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
      queryClient.invalidateQueries({
        queryKey: ["cost-centers", costCompanyId],
      }),
    ])

  const mutation = useMutation({
    mutationFn: (data: FormData) => {
      const body: EmployeeUpdate = { version: snapshot.version }
      if (data.name !== snapshot.name) body.name = data.name
      const gender =
        data.gender === "male" || data.gender === "female" ? data.gender : null
      if (gender !== snapshot.gender) body.gender = gender
      if (snapshot.status !== "terminated") {
        if (data.departmentId !== snapshot.department.id) {
          body.department_id = data.departmentId
        }
        if (data.positionId !== snapshot.position.id) {
          body.position_id = data.positionId
        }
        const supervisorId =
          data.supervisorId === NO_SUPERVISOR ? null : data.supervisorId
        if (supervisorId !== (snapshot.supervisor?.id ?? null)) {
          body.supervisor_id = supervisorId
        }
        const costCenterId =
          data.costCenterId === UNASSIGNED ? null : data.costCenterId
        if (costCenterId !== (snapshot.cost_center?.id ?? null)) {
          body.cost_center_id = costCenterId
        }
      }
      return EmployeesService.updateEmployee({
        path: { employee_id: snapshot.id },
        body,
      })
    },
    onSuccess: async () => {
      await invalidateCurrentOptions()
      showSuccessToast(t("employees.edit.toast"), {
        testId: "employee-updated-toast",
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
      setCostCompanyId(employee.cost_center?.company_id ?? "")
      form.reset(formValues(employee))
    } else {
      onClose()
    }
  }

  const companies = companiesQuery.data?.data ?? []
  const administrativeCompany =
    companies.find((company) => company.id === snapshot.company.id) ??
    snapshot.company
  const departments = uniqueById([
    snapshot.department,
    ...(departmentsQuery.data?.data ?? []),
  ]).filter(
    (department) =>
      department.id === snapshot.department.id ||
      (administrativeCompany.is_active && department.is_active),
  )
  const positions = uniqueById([
    snapshot.position,
    ...(positionsQuery.data?.data ?? []),
  ]).filter(
    (position) =>
      position.id === snapshot.position.id ||
      (administrativeCompany.is_active && position.is_active),
  )
  const supervisors: EmployeeSupervisorPublic[] = (
    employeesQuery.data?.data ?? []
  ).filter(
    (candidate) =>
      candidate.id !== snapshot.id &&
      candidate.company.id === snapshot.company.id &&
      candidate.status !== "terminated",
  )
  if (
    snapshot.supervisor &&
    !supervisors.some((candidate) => candidate.id === snapshot.supervisor?.id)
  ) {
    supervisors.unshift(snapshot.supervisor)
  }
  const selectedCostCompany = companies.find(
    (company) => company.id === costCompanyId,
  )
  const costCenters = costCentersQuery.data?.data ?? []
  const costCenterById = new Map(
    costCenters.map((center) => [center.id, center]),
  )
  const costCenterOptions = costCenters
    .filter(
      (center) =>
        center.id === snapshot.cost_center?.id ||
        (selectedCostCompany?.is_active && center.is_active),
    )
    .map((center) => ({
      value: center.id,
      label: `${getCostCenterPath(center, costCenterById)} (${t(
        center.is_active ? "administrative.active" : "administrative.inactive",
      )})`,
    }))
  if (
    snapshot.cost_center &&
    !costCenterOptions.some(
      (option) => option.value === snapshot.cost_center?.id,
    )
  ) {
    costCenterOptions.unshift({
      value: snapshot.cost_center.id,
      label: `${formatCostCenterPath(snapshot.cost_center.path)} (${t(
        snapshot.cost_center.is_active
          ? "administrative.active"
          : "administrative.inactive",
      )})`,
    })
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="edit-employee"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Pencil />
        {t("employees.edit.title")}
      </DropdownMenuItem>
      <DialogContent
        className="max-h-[calc(100vh-2rem)] overflow-y-auto sm:max-w-2xl"
        data-testid="edit-employee-dialog"
      >
        <DialogHeader>
          <DialogTitle>{t("employees.edit.title")}</DialogTitle>
          <DialogDescription>
            {t("employees.edit.description")}
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-3 rounded-md border p-3 text-sm md:grid-cols-2">
          <div>
            <span className="text-muted-foreground">
              {t("employees.form.codeLabel")}
            </span>
            <p data-testid="edit-employee-code">{snapshot.code}</p>
          </div>
          <div>
            <span className="text-muted-foreground">
              {t("employees.form.companyLabel")}
            </span>
            <p
              className="flex flex-wrap items-center gap-2"
              data-testid="edit-employee-company"
            >
              {snapshot.company.code} · {snapshot.company.name}
              {!snapshot.company.is_active && (
                <Badge variant="secondary">
                  {t("administrative.inactive")}
                </Badge>
              )}
            </p>
          </div>
          <div>
            <span className="text-muted-foreground">
              {t("employees.form.hireDateLabel")}
            </span>
            <p data-testid="edit-employee-hire-date">{snapshot.hire_date}</p>
          </div>
          <div>
            <span className="text-muted-foreground">
              {t("employees.form.statusLabel")}
            </span>
            <div className="mt-1" data-testid="edit-employee-status">
              <EmployeeStatusBadge status={snapshot.status} />
            </div>
          </div>
        </div>
        {snapshot.status === "terminated" && (
          <p
            className="mt-3 text-sm font-medium"
            data-testid="edit-employee-frozen-snapshot"
          >
            {t("employees.detail.snapshotLabel")}
          </p>
        )}
        <Form {...form}>
          <form onSubmit={form.handleSubmit((data) => mutation.mutate(data))}>
            <div className="grid gap-4 py-4 md:grid-cols-2">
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
                        data-testid="edit-employee-name-input"
                        aria-label={t("employees.form.nameLabel")}
                      />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <EmployeeFormSelect
                control={form.control}
                name="gender"
                label={t("employees.form.genderLabel")}
                placeholder={t("employees.form.genderPlaceholder")}
                testId="edit-employee-gender"
                options={[
                  {
                    value: UNSPECIFIED,
                    label: t("employees.gender.unspecified"),
                  },
                  { value: "male", label: t("employees.gender.male") },
                  { value: "female", label: t("employees.gender.female") },
                ]}
              />
              {snapshot.status === "terminated" ? (
                <FrozenAssignments
                  employee={snapshot}
                  costCompany={selectedCostCompany}
                />
              ) : (
                <>
                  <EmployeeFormSelect
                    control={form.control}
                    name="departmentId"
                    required
                    disabled={departmentsQuery.isPending}
                    label={t("employees.form.departmentLabel")}
                    placeholder={t("employees.form.departmentPlaceholder")}
                    testId="edit-employee-department"
                    options={departments.map((department) => ({
                      value: department.id,
                      label: `${department.code} · ${department.name}${
                        department.is_active
                          ? ""
                          : ` (${t("administrative.inactive")})`
                      }`,
                    }))}
                  />
                  <EmployeeFormSelect
                    control={form.control}
                    name="positionId"
                    required
                    disabled={positionsQuery.isPending}
                    label={t("employees.form.positionLabel")}
                    placeholder={t("employees.form.positionPlaceholder")}
                    testId="edit-employee-position"
                    options={positions.map((position) => ({
                      value: position.id,
                      label: `${position.code} · ${position.name}${
                        position.is_active
                          ? ""
                          : ` (${t("administrative.inactive")})`
                      }`,
                    }))}
                  />
                  <EmployeeFormSelect
                    control={form.control}
                    name="supervisorId"
                    disabled={employeesQuery.isPending}
                    label={t("employees.form.supervisorLabel")}
                    placeholder={t("employees.form.supervisorPlaceholder")}
                    testId="edit-employee-supervisor"
                    options={[
                      {
                        value: NO_SUPERVISOR,
                        label: t("employees.form.noSupervisor"),
                      },
                      ...supervisors.map((supervisor) => ({
                        value: supervisor.id,
                        label: `${supervisor.code} · ${supervisor.name}${
                          supervisor.status === "terminated"
                            ? ` (${t("employees.status.terminated")})`
                            : ""
                        }`,
                      })),
                    ]}
                  />
                  <div className="space-y-2">
                    <label
                      className="text-sm font-medium"
                      htmlFor="edit-cost-company"
                    >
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
                        id="edit-cost-company"
                        className="w-full"
                        aria-label={t("employees.form.costCompanyLabel")}
                        data-testid="edit-employee-cost-company"
                      >
                        <SelectValue
                          placeholder={t(
                            "employees.form.costCompanyPlaceholder",
                          )}
                        />
                      </SelectTrigger>
                      <SelectContent>
                        {companies
                          .filter(
                            (company) =>
                              company.is_active ||
                              company.id === snapshot.cost_center?.company_id,
                          )
                          .map((company) => (
                            <SelectItem key={company.id} value={company.id}>
                              {company.code} · {company.name}
                              {company.is_active
                                ? ""
                                : ` (${t("administrative.inactive")})`}
                            </SelectItem>
                          ))}
                      </SelectContent>
                    </Select>
                  </div>
                  <EmployeeFormSelect
                    control={form.control}
                    name="costCenterId"
                    disabled={!costCompanyId || costCentersQuery.isPending}
                    label={t("employees.form.costCenterLabel")}
                    placeholder={t("employees.form.costCenterPlaceholder")}
                    testId="edit-employee-cost-center"
                    options={[
                      { value: UNASSIGNED, label: t("employees.unassigned") },
                      ...costCenterOptions,
                    ]}
                  />
                </>
              )}
            </div>
            <p className="text-sm text-muted-foreground">
              {t(
                snapshot.status === "terminated"
                  ? "employees.edit.frozenHint"
                  : "employees.edit.inactiveHint",
              )}
            </p>
            <DialogFooter className="mt-4">
              <DialogClose asChild>
                <Button
                  type="button"
                  variant="outline"
                  data-testid="cancel-edit-employee"
                  disabled={mutation.isPending}
                >
                  {t("employees.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="save-edit-employee"
                loading={mutation.isPending}
              >
                {t("employees.edit.save")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
