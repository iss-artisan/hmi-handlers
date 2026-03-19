"""ROS 2 客户端接口。"""
from abc import ABC, abstractmethod
from typing import Any, List, Dict

from src.domain.schemas.battery import BatteryInfo
from src.domain.schemas.vr_device import VRDevice
from src.domain.schemas.fault import FaultInfo
from src.domain.schemas.robot import RobotData


class IROS2Client(ABC):
    """ROS 2 客户端接口。"""

    @abstractmethod
    async def get_joint_sensors(self) -> Dict[str, Any]:
        """从 ROS 2 话题获取关节传感器数据。

        Returns:
            关节传感器数据字典
        """
        pass

    @abstractmethod
    async def get_battery_info(self) -> BatteryInfo:
        """从 ROS 2 话题获取电池信息。

        Returns:
            电池信息
        """
        pass

    @abstractmethod
    async def get_vr_status(self) -> VRDevice:
        """从 ROS 2 话题获取 VR 设备状态。

        Returns:
            VR 设备状态
        """
        pass

    @abstractmethod
    async def set_control_values(self, controls) -> bool:
        """通过 ROS 2 话题设置控制值。

        Args:
            controls: 要设置的控制项列表

        Returns:
            成功返回 True
        """
        pass

    @abstractmethod
    async def get_fault_info(self) -> List[FaultInfo]:
        """从 ROS 2 话题获取故障信息。

        Returns:
            故障信息列表
        """
        pass

    @abstractmethod
    async def get_robot_info(self) -> RobotData:
        """从 ROS 2 话题获取机器人信息。

        Returns:
            机器人信息
        """
        pass

    @abstractmethod
    async def initialize(self) -> None:
        """初始化 ROS 2 客户端并订阅话题。"""
        pass

    @abstractmethod
    async def shutdown(self) -> None:
        """关闭 ROS 2 客户端。"""
        pass
