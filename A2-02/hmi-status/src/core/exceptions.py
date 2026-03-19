"""自定义异常模块。

提供统一的异常处理机制，包括：
1. 应用基础异常类
2. 业务异常类
3. 外部服务异常类
4. 异常处理器
"""
from typing import Any, Dict
from fastapi import HTTPException, status, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from loguru import logger

from src.core.error_codes import RobotErrors, get_error_message
from src.core.field_translations import FIELD_NAME_MAP, ERROR_TYPE_MAP


# ========== 异常基类 ==========
class AppException(HTTPException):
    """应用基础异常类。

    所有自定义异常都应继承此类，提供统一的错误响应格式。
    """

    def __init__(
        self,
        message: str = "业务错误",
        code: int = RobotErrors.DATA_INVALID,
        data: Any = None,
        status_code: int = status.HTTP_200_OK,
    ):
        """初始化应用异常。

        Args:
            message: 错误消息（对用户友好）
            code: 应用特定错误码（用于定位问题）
            data: 额外数据（可选）
            status_code: HTTP 状态码
        """
        super().__init__(status_code=status_code, detail=message)
        self.message = message
        self.code = code
        self.data = data

    def __str__(self) -> str:
        return f"[{hex(self.code)}] {self.message}"

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含错误信息的字典
        """
        return {
            "code": self.code,
            "message": self.message,
            "data": self.data,
        }


# ========== 业务异常类 ==========
class ValidationException(AppException):
    """参数验证异常。

    用于请求参数验证失败的场景。
    """

    def __init__(self, message: str = "参数验证失败", data: Any = None):
        super().__init__(
            message=message,
            code=RobotErrors.DATA_INVALID,
            data=data,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )


class RobotException(AppException):
    """机器人模块异常。

    用于机器人相关操作失败的场景。
    """

    def __init__(
        self,
        message: str = "机器人操作失败",
        code: int = RobotErrors.ROBOT_OFFLINE,
        data: Any = None,
    ):
        super().__init__(message=message, code=code, data=data)


class ExternalServiceException(AppException):
    """外部服务调用失败异常。

    用于调用外部服务（如 Agent、HTTP API）失败的场景。
    """

    def __init__(self, detail: str = "外部服务错误", code: int = RobotErrors.EXTERNAL_SERVICE_ERROR):
        super().__init__(
            message=detail,
            code=code,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class ROS2Exception(AppException):
    """ROS 2 相关错误异常。

    用于 ROS 2 通信、话题订阅等失败的场景。
    """

    def __init__(
        self,
        detail: str = "ROS 2 错误",
        code: int = RobotErrors.ROS2_TOPIC_ERROR,
    ):
        super().__init__(
            message=detail,
            code=code,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class TimeoutException(AppException):
    """超时异常。

    用于请求超时的场景。
    """

    def __init__(self, detail: str = "请求超时"):
        super().__init__(
            message=detail,
            code=RobotErrors.ROS2_TOPIC_ERROR,
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        )


# ========== 错误消息翻译 ==========
def translate_error_message(error: dict) -> tuple[str, int]:
    """将 Pydantic 验证错误信息翻译成中文。

    Args:
        error: Pydantic 错误字典，包含 loc、msg、type 等字段

    Returns:
        (错误消息，错误码) 元组
    """
    loc = error.get("loc", [])
    msg = error.get("msg", "")
    error_type = error.get("type", "")

    # 特殊处理 JSON 解析错误
    if (
        error_type == "json_invalid"
        or "JSON decode error" in msg
        or "json.decoder.JSONDecodeError" in error_type
    ):
        return "请求体 JSON 格式错误，请检查 JSON 语法", RobotErrors.DATA_INVALID

    # 判断错误类型并返回对应错误码
    error_code = RobotErrors.DATA_INVALID

    # 缺少参数
    if "missing" in error_type or "field required" in msg or "value_error.missing" in error_type:
        error_code = RobotErrors.RESPONSE_EMPTY
    # 类型错误
    elif "type_error" in error_type or "Input should be a valid" in msg or "unable to parse" in msg:
        error_code = RobotErrors.DATA_INVALID
    # 格式错误
    elif "invalid" in error_type or "format" in error_type.lower():
        error_code = RobotErrors.DATA_INVALID
    # 值错误
    elif "value_error" in error_type:
        error_code = RobotErrors.DATA_INVALID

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


# ========== 异常处理器 ==========
async def validation_exception_handler(
    request: Request, exc: RequestValidationError | ValidationError
) -> JSONResponse:
    """处理请求参数验证异常。

    将 Pydantic 验证错误转换为友好的中文错误消息。

    Args:
        request: FastAPI 请求对象
        exc: 验证异常对象

    Returns:
        JSON 响应
    """
    errors = exc.errors() if hasattr(exc, "errors") else []

    # 生成更友好的中文错误消息和对应的错误码
    error_results = [translate_error_message(error) for error in errors]
    error_messages = [result[0] for result in error_results]
    # 使用第一个错误的错误码
    error_code = error_results[0][1] if error_results else RobotErrors.DATA_INVALID

    # 将错误信息转换为可序列化的格式
    serializable_errors = [
        {
            "field": " -> ".join(str(loc) for loc in error.get("loc", [])),
            "message": error.get("msg", ""),
            "type": error.get("type", ""),
            "input": error.get("input", None),
        }
        for error in errors
    ]

    logger.warning(f"参数验证失败：{error_messages}")

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "code": error_code,
            "message": f"{'; '.join(error_messages)}",
            "data": {"errors": serializable_errors} if serializable_errors else None,
        },
    )


async def response_validation_handler(
    request: Request, exc: ResponseValidationError
) -> JSONResponse:
    """处理响应验证异常。

    服务器响应格式错误，不应暴露详细错误给客户端。

    Args:
        request: FastAPI 请求对象
        exc: 响应验证异常对象

    Returns:
        JSON 响应
    """
    logger.error(f"响应验证失败：{exc}")

    # 获取原始错误信息并清理不可序列化对象
    raw_errors = exc.errors() if hasattr(exc, "errors") else str(exc)
    clean_errors = make_serializable(raw_errors)

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "code": RobotErrors.ROS2_TOPIC_ERROR,
            "message": "服务器响应格式错误",
            "data": {
                "detail": "响应数据格式验证失败，请检查服务器日志",
                "errors": clean_errors,
            },
        },
    )


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    """处理应用自定义异常。

    统一的业务异常响应格式。

    Args:
        request: FastAPI 请求对象
        exc: 应用异常对象

    Returns:
        JSON 响应
    """
    logger.warning(f"业务异常：[{hex(exc.code)}] {exc.message}")

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.code,
            "message": exc.message,
            "data": exc.data,
        },
    )


async def catch_all_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """捕获所有未被处理的异常。

    防止程序崩溃，提供友好的错误响应。

    Args:
        request: FastAPI 请求对象
        exc: 未处理的异常对象

    Returns:
        JSON 响应
    """
    logger.error(f"未捕获的异常：{type(exc).__name__}: {exc}", exc_info=True)

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "code": RobotErrors.ROS2_TOPIC_ERROR,
            "message": "服务器内部错误",
            "data": None,
        },
    )


async def timeout_exception_handler(request: Request, exc: TimeoutException) -> JSONResponse:
    """处理超时异常。

    Args:
        request: FastAPI 请求对象
        exc: 超时异常对象

    Returns:
        JSON 响应
    """
    logger.warning(f"请求超时：{exc.message}")

    return JSONResponse(
        status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        content={
            "code": exc.code,
            "message": exc.message,
            "data": exc.data,
        },
    )


# ========== 工具函数 ==========
def make_serializable(obj: Any) -> Any:
    """递归清理不可序列化的对象。

    将对象转换为 JSON 可序列化的格式。

    Args:
        obj: 任意对象

    Returns:
        可序列化的对象
    """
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


def create_error_response(
    code: int, message: str = None, data: Any = None, status_code: int = 200
) -> JSONResponse:
    """创建统一的错误响应。

    用于在视图中直接返回错误响应。

    Args:
        code: 错误码
        message: 错误消息
        data: 额外数据
        status_code: HTTP 状态码

    Returns:
        JSON 响应
    """
    if message is None:
        message = get_error_message(code)

    return JSONResponse(
        status_code=status_code,
        content={
            "code": code,
            "message": message,
            "data": data,
        },
    )
