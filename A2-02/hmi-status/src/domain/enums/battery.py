"""电池状态枚举。"""
from enum import Enum


class BatteryState(str, Enum):
    """电池充电状态。"""

    UNDEFINED = "kUndefined"  # 未定义
    MANUAL_CHARGING = "kManualCharging"  # 手动充电
    AUTOMATIC_CHARGING = "kAutomaticCharging"  # 自动充电

    @classmethod
    def get_description(cls, state: str) -> str:
        """获取电池状态的中文描述。

        Args:
            state: 电池状态

        Returns:
            中文描述
        """
        descriptions = {
            cls.UNDEFINED: "未定义",
            cls.MANUAL_CHARGING: "手动充电",
            cls.AUTOMATIC_CHARGING: "自动充电",
        }
        return descriptions.get(state, "未知")
