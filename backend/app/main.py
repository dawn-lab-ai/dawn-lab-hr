from pathlib import Path

import sentry_sdk
from fastapi import FastAPI
from fastapi.routing import APIRoute
from starlette.middleware.cors import CORSMiddleware

from app.administrative.authorization import AuthorizationDenied
from app.administrative.department_service import (
    DepartmentCodeConflict,
    DepartmentCompanyMismatch,
    DepartmentCycle,
    DepartmentDeleteProtected,
    DepartmentNotFound,
    DepartmentParentInactive,
    DepartmentParentNotFound,
    DepartmentVersionConflict,
)
from app.administrative.http_errors import (
    authorization_denied_response,
    company_code_conflict_response,
    company_delete_protected_response,
    company_inactive_response,
    company_not_found_response,
    company_version_conflict_response,
    department_code_conflict_response,
    department_company_mismatch_response,
    department_cycle_response,
    department_delete_protected_response,
    department_not_found_response,
    department_parent_inactive_response,
    department_parent_not_found_response,
    department_version_conflict_response,
)
from app.administrative.service import (
    CompanyCodeConflict,
    CompanyDeleteProtected,
    CompanyInactive,
    CompanyNotFound,
    CompanyVersionConflict,
)
from app.api.main import api_router
from app.core.config import settings
from app.cost_centers.http_errors import (
    cost_center_code_conflict_response,
    cost_center_company_mismatch_response,
    cost_center_cycle_response,
    cost_center_delete_protected_response,
    cost_center_migration_target_inactive_response,
    cost_center_migration_target_invalid_response,
    cost_center_not_found_response,
    cost_center_parent_inactive_response,
    cost_center_parent_not_found_response,
    cost_center_version_conflict_response,
)
from app.cost_centers.service import (
    CostCenterCodeConflict,
    CostCenterCompanyMismatch,
    CostCenterCycle,
    CostCenterDeleteProtected,
    CostCenterMigrationTargetInactive,
    CostCenterMigrationTargetInvalid,
    CostCenterNotFound,
    CostCenterParentInactive,
    CostCenterParentNotFound,
    CostCenterVersionConflict,
)
from app.employees.assignments import (
    EmployeeCostReferenceChanged,
    EmployeeCostReferenceNotWorking,
)
from app.employees.http_errors import (
    employee_administrative_company_mismatch_response,
    employee_code_conflict_response,
    employee_constraint_conflict_response,
    employee_cost_center_inactive_response,
    employee_date_correction_invalid_response,
    employee_delete_protected_response,
    employee_delete_terminated_response,
    employee_department_inactive_response,
    employee_handover_incomplete_response,
    employee_hire_date_in_future_response,
    employee_not_found_response,
    employee_not_probation_response,
    employee_not_terminated_response,
    employee_not_working_response,
    employee_position_inactive_response,
    employee_rehire_date_before_termination_response,
    employee_responsibility_company_mismatch_response,
    employee_responsibility_conflict_response,
    employee_responsibility_not_found_response,
    employee_responsibility_not_working_response,
    employee_snapshot_not_terminated_response,
    employee_supervisor_company_mismatch_response,
    employee_supervisor_cycle_response,
    employee_supervisor_not_found_response,
    employee_supervisor_not_working_response,
    employee_termination_date_before_hire_response,
    employee_termination_date_in_future_response,
    employee_transfer_same_company_response,
    employee_version_conflict_response,
)
from app.employees.responsibilities import (
    EmployeeResponsibilityCompanyMismatch,
    EmployeeResponsibilityConflict,
    EmployeeResponsibilityNotFound,
    EmployeeResponsibilityNotWorking,
)
from app.employees.service import (
    EmployeeAdministrativeCompanyMismatch,
    EmployeeCodeConflict,
    EmployeeConstraintConflict,
    EmployeeCostCenterInactive,
    EmployeeDateCorrectionInvalid,
    EmployeeDeleteProtected,
    EmployeeDeleteTerminated,
    EmployeeDepartmentInactive,
    EmployeeHandoverIncomplete,
    EmployeeHireDateInFuture,
    EmployeeNotFound,
    EmployeeNotProbation,
    EmployeeNotTerminated,
    EmployeeNotWorking,
    EmployeePositionInactive,
    EmployeeRehireDateBeforeTermination,
    EmployeeSnapshotNotTerminated,
    EmployeeSupervisorCompanyMismatch,
    EmployeeSupervisorCycle,
    EmployeeSupervisorNotFound,
    EmployeeSupervisorNotWorking,
    EmployeeTerminationDateBeforeHire,
    EmployeeTerminationDateInFuture,
    EmployeeTransferSameCompany,
    EmployeeVersionConflict,
)
from app.positions.http_errors import (
    position_code_conflict_response,
    position_delete_protected_response,
    position_not_found_response,
    position_version_conflict_response,
)
from app.positions.service import (
    PositionCodeConflict,
    PositionDeleteProtected,
    PositionNotFound,
    PositionVersionConflict,
)

FRONTEND_DIR = Path(__file__).parent / "frontend"


def custom_generate_unique_id(route: APIRoute) -> str:
    return f"{route.tags[0]}-{route.name}"


if settings.SENTRY_DSN and settings.FASTAPI_ENV != "development":
    sentry_sdk.init(dsn=str(settings.SENTRY_DSN), enable_tracing=True)

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    generate_unique_id_function=custom_generate_unique_id,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_HOST],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(AuthorizationDenied, authorization_denied_response)
app.add_exception_handler(CompanyCodeConflict, company_code_conflict_response)
app.add_exception_handler(CompanyDeleteProtected, company_delete_protected_response)
app.add_exception_handler(CompanyInactive, company_inactive_response)
app.add_exception_handler(CompanyNotFound, company_not_found_response)
app.add_exception_handler(CompanyVersionConflict, company_version_conflict_response)
app.add_exception_handler(DepartmentCodeConflict, department_code_conflict_response)
app.add_exception_handler(
    DepartmentCompanyMismatch, department_company_mismatch_response
)
app.add_exception_handler(DepartmentCycle, department_cycle_response)
app.add_exception_handler(
    DepartmentDeleteProtected, department_delete_protected_response
)
app.add_exception_handler(DepartmentNotFound, department_not_found_response)
app.add_exception_handler(DepartmentParentInactive, department_parent_inactive_response)
app.add_exception_handler(
    DepartmentParentNotFound, department_parent_not_found_response
)
app.add_exception_handler(
    DepartmentVersionConflict, department_version_conflict_response
)
app.add_exception_handler(CostCenterCodeConflict, cost_center_code_conflict_response)
app.add_exception_handler(
    CostCenterCompanyMismatch, cost_center_company_mismatch_response
)
app.add_exception_handler(CostCenterCycle, cost_center_cycle_response)
app.add_exception_handler(
    CostCenterDeleteProtected, cost_center_delete_protected_response
)
app.add_exception_handler(
    CostCenterMigrationTargetInactive, cost_center_migration_target_inactive_response
)
app.add_exception_handler(
    CostCenterMigrationTargetInvalid, cost_center_migration_target_invalid_response
)
app.add_exception_handler(CostCenterNotFound, cost_center_not_found_response)
app.add_exception_handler(
    CostCenterParentInactive, cost_center_parent_inactive_response
)
app.add_exception_handler(
    CostCenterParentNotFound, cost_center_parent_not_found_response
)
app.add_exception_handler(
    CostCenterVersionConflict, cost_center_version_conflict_response
)
app.add_exception_handler(PositionCodeConflict, position_code_conflict_response)
app.add_exception_handler(PositionDeleteProtected, position_delete_protected_response)
app.add_exception_handler(PositionNotFound, position_not_found_response)
app.add_exception_handler(PositionVersionConflict, position_version_conflict_response)
app.add_exception_handler(EmployeeCodeConflict, employee_code_conflict_response)
app.add_exception_handler(EmployeeVersionConflict, employee_version_conflict_response)
app.add_exception_handler(EmployeeNotProbation, employee_not_probation_response)
app.add_exception_handler(EmployeeNotWorking, employee_not_working_response)
app.add_exception_handler(
    EmployeeHandoverIncomplete, employee_handover_incomplete_response
)
app.add_exception_handler(
    EmployeeTransferSameCompany, employee_transfer_same_company_response
)
app.add_exception_handler(
    EmployeeConstraintConflict, employee_constraint_conflict_response
)
app.add_exception_handler(
    EmployeeCostReferenceChanged, employee_constraint_conflict_response
)
app.add_exception_handler(
    EmployeeCostReferenceNotWorking, cost_center_delete_protected_response
)
app.add_exception_handler(
    EmployeeAdministrativeCompanyMismatch,
    employee_administrative_company_mismatch_response,
)
app.add_exception_handler(
    EmployeeHireDateInFuture, employee_hire_date_in_future_response
)
app.add_exception_handler(
    EmployeeTerminationDateBeforeHire,
    employee_termination_date_before_hire_response,
)
app.add_exception_handler(
    EmployeeTerminationDateInFuture,
    employee_termination_date_in_future_response,
)
app.add_exception_handler(
    EmployeeRehireDateBeforeTermination,
    employee_rehire_date_before_termination_response,
)
app.add_exception_handler(EmployeeNotTerminated, employee_not_terminated_response)
app.add_exception_handler(
    EmployeeDepartmentInactive, employee_department_inactive_response
)
app.add_exception_handler(
    EmployeeCostCenterInactive, employee_cost_center_inactive_response
)
app.add_exception_handler(EmployeePositionInactive, employee_position_inactive_response)
app.add_exception_handler(
    EmployeeSupervisorCompanyMismatch,
    employee_supervisor_company_mismatch_response,
)
app.add_exception_handler(EmployeeSupervisorCycle, employee_supervisor_cycle_response)
app.add_exception_handler(
    EmployeeSupervisorNotFound, employee_supervisor_not_found_response
)
app.add_exception_handler(
    EmployeeSupervisorNotWorking, employee_supervisor_not_working_response
)
app.add_exception_handler(EmployeeNotFound, employee_not_found_response)
app.add_exception_handler(EmployeeDeleteProtected, employee_delete_protected_response)
app.add_exception_handler(EmployeeDeleteTerminated, employee_delete_terminated_response)
app.add_exception_handler(
    EmployeeDateCorrectionInvalid, employee_date_correction_invalid_response
)
app.add_exception_handler(
    EmployeeSnapshotNotTerminated, employee_snapshot_not_terminated_response
)
app.add_exception_handler(
    EmployeeResponsibilityNotFound, employee_responsibility_not_found_response
)
app.add_exception_handler(
    EmployeeResponsibilityCompanyMismatch,
    employee_responsibility_company_mismatch_response,
)
app.add_exception_handler(
    EmployeeResponsibilityNotWorking, employee_responsibility_not_working_response
)
app.add_exception_handler(
    EmployeeResponsibilityConflict, employee_responsibility_conflict_response
)
app.include_router(api_router, prefix=settings.API_V1_STR)
app.frontend("/", directory=FRONTEND_DIR)
