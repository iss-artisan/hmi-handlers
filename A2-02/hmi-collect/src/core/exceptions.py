from __future__ import annotations

"""
全局异常定义与 FastAPI 异常处理器。

目标：
- 返回结构统一：{code, message, data}
- 业务异常与参数校验异常分层处理
- 日志清晰：定位是“参数问题”还是“服务内部问题”
"""

from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from core.error_codes import CommonErrors


class AppException(Exception):
    """
    业务异常基类。

    - code：业务/通用错误码（建议使用 `core/error_codes.py` 内的常量）
    - data：可选的额外信息，便于定位问题
    """

    def __init__(self, message: str, code: int = CommonErrors.BUSINESS_ERROR, data: Any = None):
        self.message = message
        self.code = code
        self.data = data

    def __str__(self) -> str:
        return self.message


class ServiceUnavailableException(AppException):
    """
    依赖服务不可用/未就绪（例如下游尚未上报 capability）。

    说明：
    - collector 的下游地址来自下游主动上报；
    - 若下游尚未上报，则 collector 无法正确下发 start/over 等请求；
    - 该异常用于显式区分“系统内部错误”与“依赖未就绪”。
    """

    def __init__(self, message: str, data: Any = None):
        super().__init__(message=message, code=CommonErrors.BUSINESS_ERROR, data=data)


def _errors_to_message_and_code(errors: list[dict]) -> tuple[str, int]:
    """
    把 pydantic/fastapi 的 errors() 转成更友好的 message，并粗粒度映射到错误码。

    说明：
    - 我们这里不做“字段中文翻译”的重实现，保持简洁；
    - 如需更精细的翻译（FIELD_NAME_MAP/ERROR_TYPE_MAP），可以在此扩展。
    """
    if not errors:
        return "参数验证失败", CommonErrors.PARAM_ERROR

    first = errors[0]
    msg = first.get("msg", "参数验证失败")
    error_type = first.get("type", "")

    # 尝试映射更具体的参数错误码
    code = CommonErrors.PARAM_ERROR
    if "missing" in error_type or "Field required" in msg or "field required" in msg:
        code = CommonErrors.PARAM_MISSING
    elif "type" in error_type or "Input should be" in msg:
        code = CommonErrors.PARAM_TYPE
    elif "json" in error_type or "JSON" in msg:
        code = CommonErrors.PARAM_FORMAT
    elif "value_error" in error_type:
        code = CommonErrors.PARAM_VALUE

    # 拼一个简短 message（只取第一条，避免过长）
    loc = first.get("loc", [])
    loc_str = " -> ".join(str(x) for x in loc) if loc else ""
    message = f"{loc_str} {msg}".strip()
    return message, code


async def app_exception_handler(_request: Request, exc: AppException) -> JSONResponse:
    """处理业务异常：HTTP 200 + code/message/data。"""
    return JSONResponse(
        status_code=200,
        content={"code": exc.code, "message": exc.message, "data": exc.data or {}},
    )


async def validation_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    """
    处理请求参数校验异常（RequestValidationError / pydantic.ValidationError）。

    - 统一 HTTP 200
    - 通过 code 表达参数错误（CommonErrors.PARAM_*）
    """
    if isinstance(exc, RequestValidationError) or isinstance(exc, ValidationError):
        errors = exc.errors()  # type: ignore[attr-defined]
    else:
        errors = []
    message, code = _errors_to_message_and_code(errors)
    return JSONResponse(
        status_code=200,
        content={"code": code, "message": message, "data": {"errors": errors}},
    )


async def response_validation_handler(_request: Request, exc: ResponseValidationError) -> JSONResponse:
    """
    处理响应校验异常（服务器返回体不符合 response_model）。

    - 这是服务端错误，不应暴露细节给客户端
    - 统一 HTTP 200，通过 code 表达服务端错误
    """
    return JSONResponse(
        status_code=200,
        content={
            "code": CommonErrors.SYSTEM_ERROR,
            "message": "服务器响应格式错误",
            "data": {},
        },
    )

