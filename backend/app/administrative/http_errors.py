from fastapi import Request, status
from fastapi.responses import JSONResponse


def authorization_denied_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_403_FORBIDDEN,
        content={
            "detail": {
                "code": "AUTH_FORBIDDEN",
                "message": "The user doesn't have enough privileges",
            }
        },
    )


def company_not_found_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={
            "detail": {
                "code": "ADMIN_ORG_COMPANY_NOT_FOUND",
                "message": "Company not found",
            }
        },
    )


def company_version_conflict_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "ADMIN_ORG_COMPANY_VERSION_CONFLICT",
                "message": "Company has changed; reload it and try again",
            }
        },
    )


def company_inactive_response(_request: Request, _exception: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "ADMIN_ORG_COMPANY_INACTIVE",
                "message": "Inactive company cannot accept new assignments",
            }
        },
    )


def company_delete_protected_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "ADMIN_ORG_COMPANY_DELETE_PROTECTED",
                "message": "Company is still referenced and cannot be deleted",
            }
        },
    )


def company_code_conflict_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "ADMIN_ORG_COMPANY_CODE_CONFLICT",
                "message": "Company code is already in use",
            }
        },
    )
