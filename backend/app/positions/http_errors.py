from fastapi import Request, status
from fastapi.responses import JSONResponse


def position_not_found_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={
            "detail": {
                "code": "POSITION_NOT_FOUND",
                "message": "Position not found",
            }
        },
    )


def position_code_conflict_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "POSITION_CODE_CONFLICT",
                "message": "Position code is already in use in this company",
            }
        },
    )


def position_delete_protected_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "POSITION_DELETE_PROTECTED",
                "message": "Position is still referenced and cannot be deleted",
            }
        },
    )


def position_version_conflict_response(
    _request: Request, _exception: Exception
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "code": "POSITION_VERSION_CONFLICT",
                "message": "Position has changed; reload it and try again",
            }
        },
    )
