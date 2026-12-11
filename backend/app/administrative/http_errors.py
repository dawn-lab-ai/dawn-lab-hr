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
