from fastapi import Request, status
from fastapi.responses import JSONResponse


def cost_center_not_found_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={
            "detail": {
                "code": "COST_CENTER_NOT_FOUND",
                "message": "Cost center not found",
            }
        },
    )


def cost_center_code_conflict_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "COST_CENTER_CODE_CONFLICT",
                "message": "Cost center code is already in use in this company",
            }
        },
    )


def cost_center_version_conflict_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "COST_CENTER_VERSION_CONFLICT",
                "message": "Cost center has changed; reload it and try again",
            }
        },
    )


def cost_center_delete_protected_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "COST_CENTER_DELETE_PROTECTED",
                "message": "Cost center still has children or references",
            }
        },
    )


def cost_center_parent_not_found_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={
            "detail": {
                "code": "COST_CENTER_PARENT_NOT_FOUND",
                "message": "Parent cost center not found",
            }
        },
    )


def cost_center_parent_inactive_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "COST_CENTER_PARENT_INACTIVE",
                "message": "Inactive cost center cannot be a new parent",
            }
        },
    )


def cost_center_company_mismatch_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "COST_CENTER_COMPANY_MISMATCH",
                "message": "Parent cost center must belong to the same company",
            }
        },
    )


def cost_center_cycle_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "COST_CENTER_CYCLE",
                "message": "Cost center parent would create a cycle",
            }
        },
    )


def cost_center_migration_target_invalid_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "COST_CENTER_MIGRATION_TARGET_INVALID",
                "message": (
                    "The migration target must be a different available "
                    "cost center or unassigned"
                ),
            }
        },
    )


def cost_center_migration_target_inactive_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "COST_CENTER_MIGRATION_TARGET_INACTIVE",
                "message": (
                    "An inactive cost center cannot accept migrated cost references"
                ),
            }
        },
    )
