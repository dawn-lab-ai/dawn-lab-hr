import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Camera } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import {
  type EmployeePublic,
  type EmployeeSnapshotCorrection,
  type EmployeeSupervisorPublic,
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
import { Form } from "@/components/ui/form"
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
} from "./EmployeeFormControls"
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
    costCenterId: z.string(),
  })
}

type FormData = z.infer<ReturnType<typeof createFormSchema>>

function formValues(employee: EmployeePublic): FormData {
  return {
    companyId: employee.company.id,
    departmentId: employee.department.id,
    positionId: employee.position.id,
    supervisorId: employee.supervisor?.id ?? NO_SUPERVISOR,
    costCenterId: employee.cost_center?.id ?? UNASSIGNED,
  }
}

function uniqueById<T extends { id: string }>(items: T[]) {
  return [...new Map(items.map((item) => [item.id, item])).values()]
}

interface CorrectEmployeeSnapshotProps {
  employee: EmployeePublic
  onClose: () => void
}

export default function CorrectEmployeeSnapshot({
  employee,
  onClose,
}: CorrectEmployeeSnapshotProps) {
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
  const companyId = form.watch("companyId")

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
      queryClient.invalidateQueries({ queryKey: ["departments", companyId] }),
      queryClient.invalidateQueries({ queryKey: ["positions", companyId] }),
      queryClient.invalidateQueries({
        queryKey: ["cost-centers", costCompanyId],
      }),
    ])

  const mutation = useMutation({
    mutationFn: (data: FormData) => {
      const body: EmployeeSnapshotCorrection = { version: snapshot.version }
      if (data.companyId !== snapshot.company.id)
        body.company_id = data.companyId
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
      return EmployeesService.correctEmployeeSnapshot({
        path: { employee_id: snapshot.id },
        body,
      })
    },
    onSuccess: async (response) => {
      setSnapshot(response.data)
      await invalidateCurrentOptions()
      showSuccessToast(t("employees.correctSnapshot.toast"), {
        testId: "employee-snapshot-corrected-toast",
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
  const departments = uniqueById([
    snapshot.department,
    ...(departmentsQuery.data?.data ?? []),
  ]).filter(
    (department) =>
      department.id === snapshot.department.id ||
      (department.company_id === companyId && department.is_active),
  )
  const positions = uniqueById([
    snapshot.position,
    ...(positionsQuery.data?.data ?? []),
  ]).filter(
    (position) =>
      position.id === snapshot.position.id ||
      (position.company_id === companyId && position.is_active),
  )
  const supervisors: EmployeeSupervisorPublic[] = (
    employeesQuery.data?.data ?? []
  )
    .filter((candidate) => candidate.id !== snapshot.id)
    .map((candidate) => ({
      id: candidate.id,
      code: candidate.code,
      name: candidate.name,
      status: candidate.status,
    }))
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

  const hasChanges = (() => {
    const values = form.watch()
    const supervisorChanged =
      (values.supervisorId === NO_SUPERVISOR ? null : values.supervisorId) !==
      (snapshot.supervisor?.id ?? null)
    const costCenterChanged =
      (values.costCenterId === UNASSIGNED ? null : values.costCenterId) !==
      (snapshot.cost_center?.id ?? null)
    return (
      values.companyId !== snapshot.company.id ||
      values.departmentId !== snapshot.department.id ||
      values.positionId !== snapshot.position.id ||
      supervisorChanged ||
      costCenterChanged
    )
  })()

  if (employee.status !== "terminated") return null

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="correct-employee-snapshot"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Camera />
        {t("employees.correctSnapshot.title")}
      </DropdownMenuItem>
      <DialogContent
        className="max-h-[calc(100vh-2rem)] overflow-y-auto sm:max-w-2xl"
        data-testid="correct-employee-snapshot-dialog"
      >
        <DialogHeader>
          <DialogTitle>{t("employees.correctSnapshot.title")}</DialogTitle>
          <DialogDescription>
            {t("employees.correctSnapshot.description", {
              code: snapshot.code,
              name: snapshot.name,
            })}
          </DialogDescription>
        </DialogHeader>
        <Form {...form}>
          <form onSubmit={form.handleSubmit((data) => mutation.mutate(data))}>
            <div className="grid gap-4 py-4 md:grid-cols-2">
              <EmployeeFormSelect
                control={form.control}
                name="companyId"
                required
                disabled={companiesQuery.isPending}
                label={t("employees.form.companyLabel")}
                placeholder={t("employees.form.companyPlaceholder")}
                testId="correct-snapshot-company"
                onValueChange={() => {
                  form.setValue("departmentId", "")
                  form.setValue("positionId", "")
                }}
                options={companies
                  .filter(
                    (company) =>
                      company.is_active || company.id === snapshot.company.id,
                  )
                  .map((company) => ({
                    value: company.id,
                    label: `${company.code} · ${company.name}${
                      company.is_active
                        ? ""
                        : ` (${t("administrative.inactive")})`
                    }`,
                  }))}
              />
              <EmployeeFormSelect
                control={form.control}
                name="departmentId"
                required
                disabled={!companyId || departmentsQuery.isPending}
                label={t("employees.form.departmentLabel")}
                placeholder={t("employees.form.departmentPlaceholder")}
                testId="correct-snapshot-department"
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
                disabled={!companyId || positionsQuery.isPending}
                label={t("employees.form.positionLabel")}
                placeholder={t("employees.form.positionPlaceholder")}
                testId="correct-snapshot-position"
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
                testId="correct-snapshot-supervisor"
                options={[
                  {
                    value: NO_SUPERVISOR,
                    label: t("employees.correctSnapshot.vacantSupervisor"),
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
                  htmlFor="correct-snapshot-cost-company"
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
                    id="correct-snapshot-cost-company"
                    className="w-full"
                    aria-label={t("employees.form.costCompanyLabel")}
                    data-testid="correct-snapshot-cost-company"
                  >
                    <SelectValue
                      placeholder={t("employees.form.costCompanyPlaceholder")}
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
                testId="correct-snapshot-cost-center"
                options={[
                  { value: UNASSIGNED, label: t("employees.unassigned") },
                  ...costCenterOptions,
                ]}
              />
            </div>
            <p
              className="text-sm text-muted-foreground"
              data-testid="correct-snapshot-preservation-hint"
            >
              {t("employees.correctSnapshot.hint")}
            </p>
            <DialogFooter className="mt-4">
              <DialogClose asChild>
                <Button
                  type="button"
                  variant="outline"
                  data-testid="cancel-correct-employee-snapshot"
                  disabled={mutation.isPending}
                >
                  {t("employees.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="correct-employee-snapshot-submit"
                loading={mutation.isPending}
                disabled={!hasChanges}
              >
                {t("employees.correctSnapshot.submit")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
