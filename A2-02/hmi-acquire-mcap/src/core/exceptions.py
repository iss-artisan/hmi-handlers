from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppException(Exception):
    # 对接链路优先依赖业务 code，因此业务异常默认仍返回 HTTP 200。
    def __init__(self, code: int, message: str, status_code: int = status.HTTP_200_OK):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


async def app_exception_handler(_: Request, exc: AppException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "message": exc.message, "data": {}},
    )


async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    first_error = exc.errors()[0] if exc.errors() else {"msg": "请求参数非法"}
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"code": 1009, "message": str(first_error.get("msg", "请求参数非法")), "data": {}},
    )
