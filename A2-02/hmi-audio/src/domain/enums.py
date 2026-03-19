"""Domain enums - 枚举类型"""

from enum import IntEnum


class ReportType(IntEnum):
    """播报类型枚举"""

    STATUS_CHECK_AND_WARNING = 1  # 状态检查与预警
    TASK_COUNTDOWN_REPORT = 2  # 任务倒计时播报
    PROGRESS_AND_STATUS_REPORT = 3  # 进度与状态播报
    TASK_END_REPORT = 4  # 任务结束播报
    BATTERY_LEVEL_REPORT = 5  # 电池电量播报
