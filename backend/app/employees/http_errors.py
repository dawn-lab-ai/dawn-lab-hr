from fastapi import Request, status
from fastapi.responses import JSONResponse


def employee_not_found_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={
            "detail": {
                "code": "EMPLOYEE_NOT_FOUND",
                "message": "Employee not found",
            }
        },
    )


def employee_version_conflict_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_VERSION_CONFLICT",
                "message": "Employee changed; reload and try again",
            }
        },
    )


def employee_not_probation_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_NOT_PROBATION",
                "message": "Only a probationary employee can be confirmed as active",
            }
        },
    )


def employee_not_working_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_NOT_WORKING",
                "message": "Terminated employee relationships require snapshot correction",
            }
        },
    )


def employee_handover_incomplete_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_HANDOVER_INCOMPLETE",
                "message": (
                    "Employee handover is incomplete; reassign or clear current "
                    "direct reports and manager responsibilities first"
                ),
            }
        },
    )


def employee_transfer_same_company_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_TRANSFER_SAME_COMPANY",
                "message": "Cross-company transfer requires a different target company",
            }
        },
    )


def employee_administrative_company_mismatch_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_ADMINISTRATIVE_COMPANY_MISMATCH",
                "message": "Department and position must belong to the employee company",
            }
        },
    )


def employee_department_inactive_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_DEPARTMENT_INACTIVE",
                "message": "Inactive department cannot accept a new assignment",
            }
        },
    )


def employee_position_inactive_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_POSITION_INACTIVE",
                "message": "Inactive position cannot accept a new assignment",
            }
        },
    )


def employee_cost_center_inactive_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_COST_CENTER_INACTIVE",
                "message": "Inactive cost center cannot accept a new assignment",
            }
        },
    )


def employee_supervisor_not_found_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={
            "detail": {
                "code": "EMPLOYEE_SUPERVISOR_NOT_FOUND",
                "message": "Supervisor employee not found",
            }
        },
    )


def employee_supervisor_company_mismatch_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_SUPERVISOR_COMPANY_MISMATCH",
                "message": "Supervisor must belong to the employee company",
            }
        },
    )


def employee_supervisor_not_working_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_SUPERVISOR_NOT_WORKING",
                "message": "Supervisor must be probationary or active",
            }
        },
    )


def employee_supervisor_cycle_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_SUPERVISOR_CYCLE",
                "message": "Supervisor would create a reporting cycle",
            }
        },
    )


def employee_hire_date_in_future_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_HIRE_DATE_IN_FUTURE",
                "message": "Hire date cannot be later than the processing date",
            }
        },
    )


def employee_termination_date_before_hire_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_TERMINATION_DATE_BEFORE_HIRE",
                "message": "Termination date cannot be earlier than the hire date",
            }
        },
    )


def employee_termination_date_in_future_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_TERMINATION_DATE_IN_FUTURE",
                "message": "Termination date cannot be later than the processing date",
            }
        },
    )


def employee_rehire_date_before_termination_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_REHIRE_DATE_BEFORE_TERMINATION",
                "message": (
                    "Re-onboarding hire date cannot be earlier than the "
                    "previous termination date"
                ),
            }
        },
    )


def employee_not_terminated_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_NOT_TERMINATED",
                "message": "Only a terminated employee can be rehired",
            }
        },
    )


def employee_constraint_conflict_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_CONSTRAINT_CONFLICT",
                "message": "Employee references or dates changed; reload and try again",
            }
        },
    )


def employee_code_conflict_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_CODE_CONFLICT",
                "message": "Employee code is already in use",
            }
        },
    )


def employee_responsibility_not_found_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={
            "detail": {
                "code": "EMPLOYEE_RESPONSIBILITY_NOT_FOUND",
                "message": "Manager employee not found; reload and try again",
            }
        },
    )


def employee_responsibility_conflict_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_RESPONSIBILITY_CONFLICT",
                "message": "Manager relationship changed; reload and try again",
            }
        },
    )


def employee_responsibility_company_mismatch_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_RESPONSIBILITY_COMPANY_MISMATCH",
                "message": "Manager must belong to the same company",
            }
        },
    )


def employee_responsibility_not_working_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_RESPONSIBILITY_NOT_WORKING",
                "message": "Manager must be a probationary or active employee",
            }
        },
    )


def employee_delete_protected_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_DELETE_PROTECTED",
                "message": (
                    "Employee is still referenced by direct reports or manager "
                    "relationships and cannot be deleted"
                ),
            }
        },
    )


def employee_delete_terminated_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_DELETE_TERMINATED",
                "message": "A terminated employee can never be physically deleted",
            }
        },
    )


def employee_date_correction_invalid_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_DATE_CORRECTION_INVALID",
                "message": (
                    "Date correction does not match the employee status and "
                    "date combination"
                ),
            }
        },
    )


def employee_snapshot_not_terminated_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "EMPLOYEE_SNAPSHOT_NOT_TERMINATED",
                "message": (
                    "Snapshot correction only applies to a terminated employee"
                ),
            }
        },
    )
