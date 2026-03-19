"""错误码定义"""
# 错误码格式: (mainMoudle << 24) | (subMoudle << 20) | (errcode)
# 主模块固定为 0x7


class ErrorCodes:
    """错误码常量"""

    # 主模块
    MAIN_MODULE = 0x7

    # 子模块
    SUB_MODULE_VOICE = 0x65  # 101 (语音)

    @staticmethod
    def make_error_code(main_module: int, sub_module: int, err_code: int) -> int:
        """生成错误码"""
        return (main_module << 24) | (sub_module << 20) | err_code


# 语音模块错误码
class VoiceErrors:
    """语音模块错误码"""

    # 参数错误
    PARAM_ERROR = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0x1
    )
    # 缺少参数
    PARAM_MISSING = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0x2
    )
    # 参数类型错误
    PARAM_TYPE = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0x3
    )
    # 参数格式错误
    PARAM_FORMAT = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0x4
    )
    # 参数值错误
    PARAM_VALUE = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0x5
    )
    # 业务错误
    BUSINESS_ERROR = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0x6
    )
    # 系统错误
    SYSTEM_ERROR = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0x7
    )
    # 网络连接不可达
    NETWORK_UNREACHABLE = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0x8
    )
    # 请求超时
    REQUEST_TIMEOUT = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0x9
    )
    # HTTP错误
    HTTP_ERROR = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0xA
    )
    # JSON解析错误
    JSON_PARSE_ERROR = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0xB
    )
    # WebSocket连接不可用
    WEBSOCKET_UNAVAILABLE = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0xC
    )
    # WebSocket请求超时
    WEBSOCKET_TIMEOUT = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0xD
    )
    # 音频播放失败
    AUDIO_PLAY_FAILED = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0xE
    )
    # 音频状态查询失败
    AUDIO_STATUS_FAILED = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0xF
    )
    # 音频设置失败
    AUDIO_SET_FAILED = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0x10
    )
    # 响应结果为空
    RESPONSE_EMPTY = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0x11
    )
    # WebSocket 未连接
    WEBSOCKET_NOT_CONNECTED = ErrorCodes.make_error_code(
        ErrorCodes.MAIN_MODULE, ErrorCodes.SUB_MODULE_VOICE, 0x12
    )
