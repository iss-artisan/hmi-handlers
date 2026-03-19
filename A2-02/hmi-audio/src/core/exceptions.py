"""全局异常处理"""
from fastapi import Request, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from typing import Any, Iterable, Tuple, Union
from fastapi.exceptions import ResponseValidationError, RequestValidationError

from src.core.error_codes import VoiceErrors
from src.core.field_translations import FIELD_NAME_MAP, ERROR_TYPE_MAP


class AppException(Exception):
    """应用异常基类"""

    def __init__(self, message: str, code: int = VoiceErrors.BUSINESS_ERROR, data: Any = None):
        self.message = message
        self.code = code
        self.data = data

    def __str__(self) -> str:
        return self.message


class ValidationException(AppException):
    """参数验证异常 - 使用参数错误码"""

    def __init__(self, message: str = "参数验证失败", data: Any = None):
        super().__init__(message, VoiceErrors.PARAM_ERROR, data)


class VoiceException(AppException):
    """语音模块异常"""

    def __init__(self, message: str, code: int = VoiceErrors.BUSINESS_ERROR, data: Any = None):
        super().__init__(message, code, data)


def translate_error_message(error: dict) -> tuple[str, int]:
    """将错误信息翻译成中文，返回（错误消息，错误码）"""
    loc = error.get("loc", [])
    msg = error.get("msg", "")
    error_type = error.get("type", "")

    # 特殊处理 JSON 解析错误
    if (
        error_type == "json_invalid"
        or "JSON decode error" in msg
        or "json.decoder.JSONDecodeError" in error_type
    ):
        return "请求体 JSON 格式错误，请检查 JSON 语法", VoiceErrors.PARAM_FORMAT

    # 判断错误类型并返回对应错误码
    error_code = VoiceErrors.PARAM_ERROR

    # 缺少参数
    if "missing" in error_type or "field required" in msg or "value_error.missing" in error_type:
        error_code = VoiceErrors.PARAM_MISSING
    # 类型错误
    elif "type_error" in error_type or "Input should be a valid" in msg or "unable to parse" in msg:
        error_code = VoiceErrors.PARAM_TYPE
    # 格式错误
    elif "invalid" in error_type or "format" in error_type.lower():
        error_code = VoiceErrors.PARAM_FORMAT
    # 值错误
    elif "value_error" in error_type:
        error_code = VoiceErrors.PARAM_VALUE

    # 翻译字段名
    loc_cn = []
    for item in loc:
        if isinstance(item, str) and item in FIELD_NAME_MAP:
            loc_cn.append(FIELD_NAME_MAP[item])
        elif isinstance(item, str):
            loc_cn.append(item)
        else:
            loc_cn.append(str(item))

    loc_str = " -> ".join(loc_cn)

    # 翻译错误类型
    msg_cn = msg
    for key, value in ERROR_TYPE_MAP.items():
        if key in error_type or key in msg:
            if key in msg:
                msg_cn = msg.replace(key, value)
            else:
                msg_cn = value
            return f"{loc_str} {msg_cn}", error_code

    return f"{loc_str} {msg_cn}", error_code


def _extract_validation_errors(
    exc: Union[ValidationError, RequestValidationError]
) -> Iterable[dict]:
    """统一提取 FastAPI/Pydantic 的校验错误列表"""
    if hasattr(exc, "errors"):
        return exc.errors()
    return []


def _build_validation_error_response(errors: Iterable[dict]) -> Tuple[int, dict]:
    """构建参数校验错误返回体（code 与 content）"""
    errors_list = list(errors)

    # 生成更友好的中文错误消息和对应的错误码
    error_results = [translate_error_message(error) for error in errors_list]
    error_messages = [result[0] for result in error_results]

    # 使用第一个错误的错误码
    error_code = error_results[0][1] if error_results else VoiceErrors.PARAM_ERROR

    # 将错误信息转换为可序列化的格式（移除不可序列化的对象）
    serializable_errors = [
        {
            "field": " -> ".join(str(loc) for loc in error.get("loc", [])),
            "message": error.get("msg", ""),
            "type": error.get("type", ""),
            "input": error.get("input", None),
        }
        for error in errors_list
    ]

    return error_code, {
        "code": error_code,
        "message": f"{'; '.join(error_messages)}",
        "data": {"errors": serializable_errors},
    }


async def request_validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """处理 FastAPI 请求参数校验异常（RequestValidationError）"""
    errors = _extract_validation_errors(exc)
    error_code, content = _build_validation_error_response(errors)
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content=content)


async def pydantic_validation_exception_handler(
    request: Request, exc: ValidationError
) -> JSONResponse:
    """处理 Pydantic 校验异常（ValidationError）"""
    errors = _extract_validation_errors(exc)
    error_code, content = _build_validation_error_response(errors)
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content=content)

def make_serializable(obj: Any) -> Any:
    """递归清理不可序列化的对象"""
    if isinstance(obj, dict):
        return {k: make_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [make_serializable(item) for item in obj]
    elif isinstance(obj, (str, int, float, bool, type(None))):
        return obj
    elif hasattr(obj, "__dict__"):
        return make_serializable(obj.__dict__)
    else:
        return f"<{type(obj).__name__}>"


async def response_validation_handler(
    request: Request, exc: ResponseValidationError
) -> JSONResponse:
    """处理响应验证异常（服务器问题，不应该暴露给客户端）"""
    # 获取原始错误信息
    raw_errors = exc.errors() if hasattr(exc, "errors") else str(exc)

    # 清理不可序列化的对象
    clean_errors = make_serializable(raw_errors)

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "code": VoiceErrors.SYSTEM_ERROR,
            "message": "服务器响应格式错误",
            "data": {"detail": "响应数据格式验证失败，请检查服务器日志", "errors": clean_errors},
        },
    )


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    """处理应用异常"""
    return JSONResponse(
        status_code=200, content={"code": exc.code, "message": exc.message, "data": exc.data}
    )
