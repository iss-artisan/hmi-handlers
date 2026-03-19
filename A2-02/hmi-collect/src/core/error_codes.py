from __future__ import annotations

"""
错误码定义（collector-handler）。

约束来自你的协议：
    Code = (mainMoudle << 24) | (subMoudle << 20) | (errcode)
其中：
    - mainMoudle 固定为 0x7
    - subMoudle 固定为 0x1
    - errcode 为 20bit（0~0xFFFFF）
"""

from core.errors import build_code


class CommonErrors:
    """通用错误码（用于参数校验、系统异常、网络异常等）。"""

    PARAM_ERROR = build_code(0x001)  # 参数错误（兜底）
    PARAM_MISSING = build_code(0x002)  # 缺少参数
    PARAM_TYPE = build_code(0x003)  # 参数类型错误
    PARAM_FORMAT = build_code(0x004)  # 参数格式错误（例如 JSON 解析失败）
    PARAM_VALUE = build_code(0x005)  # 参数值不合法

    BUSINESS_ERROR = build_code(0x006)  # 业务错误（兜底）
    SYSTEM_ERROR = build_code(0x007)  # 系统错误（兜底）

    # 依赖/下游相关（collector 需要下游上报能力后才可下发任务）
    DOWNSTREAM_CAPABILITY_NOT_READY = build_code(0x010)  # 下游能力未就绪（未上报）
    DOWNSTREAM_START_FAILED = build_code(0x011)  # 下游开始采集下发失败
    DOWNSTREAM_OVER_FAILED = build_code(0x012)  # 下游结束采集下发失败

