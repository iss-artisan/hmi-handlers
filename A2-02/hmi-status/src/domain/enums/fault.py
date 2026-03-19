"""故障级别枚举。"""
from enum import Enum


class FaultLevel(int, Enum):
    """故障级别。"""

    WARNING = 0  # 警告
    INFO = 1  # 提示
    ERROR = 2  # 错误
