from typing import Any, Optional
from fastapi.responses import JSONResponse
from fastapi.exceptions import HTTPException


def error_response(code: int, msg: str, data: Optional[Any] = None) -> JSONResponse:

    raise HTTPException(
        status_code=code,
        detail=msg
    )


def success_response(msg: str = "success", data: Optional[Any] = None) -> dict:

    return {
        "code": 200,
        "msg": msg,
        "data": data
    }