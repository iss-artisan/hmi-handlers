from __future__ import annotations

from dataclasses import dataclass


MAIN_MODULE = 0x7
SUB_MODULE = 0x2


def make_code(errcode: int, *, main: int = MAIN_MODULE, sub: int = SUB_MODULE) -> int:
    """
    统一错误码：UINT32，按位拼装。

    Code = (main << 24) | (sub << 20) | (errcode)

    - main: 8 bit
    - sub : 4 bit
    - errcode: 20 bit
    """
    if not (0 <= main <= 0xFF):
        raise ValueError("main must be uint8")
    if not (0 <= sub <= 0xF):
        raise ValueError("sub must be uint4")
    if not (0 <= errcode <= 0xFFFFF):
        raise ValueError("errcode must be uint20")
    return (main << 24) | (sub << 20) | errcode


@dataclass(frozen=True)
class ErrorDef:
    errcode: int
    message: str

    @property
    def code(self) -> int:
        return make_code(self.errcode)


class Errors:
    """
    errcode 约定：
    - 0x00000 - 0x0FFFF: 通用/参数/配置/外部依赖
    - 0x10000 - 0x1FFFF: 预处理流程
    - 0x20000 - 0x2FFFF: MCAP/ROS2 解析
    - 其余保留扩展
    """

    OK = ErrorDef(0x00000, "OK")

    # 通用
    BAD_REQUEST = ErrorDef(0x00001, "请求参数错误")
    NOT_FOUND = ErrorDef(0x00002, "资源不存在")
    INTERNAL = ErrorDef(0x00003, "内部错误")
    CONFIG_ERROR = ErrorDef(0x00004, "配置错误")

    # Agent 通信
    AGENT_REQUEST_FAILED = ErrorDef(0x00020, "调用 Agent 失败")

    # 预处理任务
    TASK_ALREADY_RUNNING = ErrorDef(0x10001, "预处理任务已在运行")
    TASK_NOT_RUNNING = ErrorDef(0x10002, "预处理任务未运行")
    PREPROCESS_FAILED = ErrorDef(0x10003, "预处理失败")
    PREPROCESS_META_FAILED = ErrorDef(0x10004, "创建 meta 信息失败")
    PREPROCESS_PARAMETERS_FAILED = ErrorDef(0x10005, "创建参数目录失败")
    PREPROCESS_CAMERA_FAILED = ErrorDef(0x10006, "生成相机信息失败")
    PREPROCESS_INTEGRITY_FAILED = ErrorDef(0x10007, "文件完整性检查失败")
    PREPROCESS_FPS_FAILED = ErrorDef(0x10008, "帧率检查失败")
    PREPROCESS_FILESIZE_FAILED = ErrorDef(0x10009, "统计文件大小失败")

    # MCAP/ROS2
    MCAP_PARSE_FAILED = ErrorDef(0x20001, "MCAP 解析失败")
    ROS2_TYPE_RESOLVE_FAILED = ErrorDef(0x20002, "ROS2 类型解析失败")
