"""错误码定义模块。

错误码格式：(mainModule << 24) | (subModule << 20) | (errcode)
- 主模块 (8 bit): 标识业务主模块
- 子模块 (4 bit): 标识业务子模块
- 错误码 (20 bit): 具体错误编号
"""


class ErrorCodes:
    """错误码常量定义。"""

    # 主模块定义
    MAIN_MODULE = 0x6  # HMI Status Handler

    # 子模块定义
    SUB_MODULE_ROBOT = 0x3  # 机器人模块


# ========== 错误码工具函数 ==========
def make_error_code(main_module: int, sub_module: int, errcode: int) -> int:
    """根据主模块、子模块和错误码生成完整错误码。

    Args:
        main_module: 主模块标识 (8 bit)
        sub_module: 子模块标识 (4 bit)
        errcode: 具体错误编号 (20 bit)

    Returns:
        完整的错误码
    """
    return (main_module << 24) | (sub_module << 20) | errcode


# ========== 机器人模块错误码 ==========
class RobotErrors:
    """机器人模块错误码。

    错误码范围：0x630000 - 0x6300FF
    """

    # 机器人状态错误 (0x01-0x0F)
    ROBOT_OFFLINE = make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_ROBOT, 0x01
    )  # 机器人离线

    RESPONSE_EMPTY = make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_ROBOT, 0x02
    )  # 响应结果为空

    DATA_INVALID = make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_ROBOT, 0x03
    )  # 数据无效

    # ROS2 通信错误 (0x10-0x2F)
    ROS2_INIT_FAILED = make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_ROBOT, 0x10
    )  # ROS2 初始化失败

    ROS2_TOPIC_ERROR = make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_ROBOT, 0x11
    )  # ROS2 话题错误

    ROS2_PUBLISH_FAILED = make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_ROBOT, 0x12
    )  # ROS2 发布失败

    # 外部服务错误 (0x30-0x4F)
    EXTERNAL_SERVICE_ERROR = make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_ROBOT, 0x30
    )  # 外部服务错误

    AGENT_REGISTER_FAILED = make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_ROBOT, 0x31
    )  # Agent 注册失败


# ========== 错误码工具函数 ==========
def get_error_message(error_code: int) -> str:
    """根据错误码获取错误消息。

    Args:
        error_code: 错误码

    Returns:
        错误消息字符串
    """
    error_messages = {
        RobotErrors.ROBOT_OFFLINE: "机器人离线",
        RobotErrors.RESPONSE_EMPTY: "响应结果为空",
        RobotErrors.DATA_INVALID: "数据无效",
        RobotErrors.ROS2_INIT_FAILED: "ROS2 初始化失败",
        RobotErrors.ROS2_TOPIC_ERROR: "ROS2 话题错误",
        RobotErrors.ROS2_PUBLISH_FAILED: "ROS2 发布失败",
        RobotErrors.EXTERNAL_SERVICE_ERROR: "外部服务错误",
        RobotErrors.AGENT_REGISTER_FAILED: "Agent 注册失败",
    }

    return error_messages.get(error_code, "未知错误")
