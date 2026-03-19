"""机器人状态服务模块。"""
import asyncio
import math
from typing import List
from loguru import logger
from src.application.interfaces.ros2_client import IROS2Client
from src.infrastructure.external.robot_info_client_impl import RobotInfoClient
from src.core.exceptions import ExternalServiceException
from src.domain.schemas.joint_sensor import JointSensor, JointSensorsResponse
from src.domain.schemas.battery import BatteryInfo, BatteryResponse
from src.domain.schemas.vr_device import VRDevice, VRDeviceResponse
from src.domain.schemas.control import ControlItem, ControlStatus
from src.domain.schemas.fault import FaultInfoResponse
from src.domain.schemas.robot import CameraInfo, RobotInfo, RobotInfoResponse
from src.domain.schemas.combined_status import CombinedStatusData, ControlItemExtended


class RobotStatusService:
    """机器人状态服务。"""

    def __init__(self, ros2_client: IROS2Client, robot_info_client: RobotInfoClient = None):
        """初始化机器人状态服务。

        Args:
            ros2_client: ROS 2 客户端实例
            robot_info_client: 机器人信息 HTTP 客户端实例
        """
        self.ros2_client = ros2_client
        self.robot_info_client = robot_info_client or RobotInfoClient()
        self.joint_name_mapping = {
            "joint31": "头部俯仰",
            "joint32": "头部旋转",
            "joint33": "腰部俯仰",
            "joint34": "升降杠高度",
        }

    async def get_joint_sensors(self) -> JointSensorsResponse:
        """获取关节传感器状态。

        Returns:
            关节传感器响应

        Raises:
            ROS2Exception: 如果 ROS 2 客户端失败
        """
        # logger.info("获取关节传感器状态")

        try:
            data = await self.ros2_client.get_joint_sensors()
            # 处理数据为空的情况
            if data is None or data == {}:
                logger.warning("关节传感器数据为空，返回空响应")
                return JointSensorsResponse(joint_sensors=None)  # 返回 null 而不是空数组
            return JointSensorsResponse(**data)
        except Exception as e:
            logger.error(f"获取关节传感器失败：{e}")
            raise

    async def get_battery_status(self) -> BatteryResponse:
        """获取电池状态。

        Returns:
            电池响应

        Raises:
            ROS2Exception: 如果 ROS 2 客户端失败
        """
        # logger.info("获取电池状态")

        try:
            battery = await self.ros2_client.get_battery_info()
            # 处理数据为空的情况
            if battery is None or battery == {}:
                logger.warning("电池数据为空，返回空响应")
                return BatteryResponse(battery=None)  # 返回 null 而不是空对象
            return BatteryResponse(battery=battery)
        except Exception as e:
            logger.error(f"获取电池状态失败：{e}")
            raise

    async def get_vr_status(self) -> VRDeviceResponse:
        """获取 VR 设备状态。

        Returns:
            VR 设备响应

        Raises:
            ROS2Exception: 如果 ROS 2 客户端失败
        """
        # logger.info("获取 VR 设备状态")

        try:
            vr_device = await self.ros2_client.get_vr_status()
            # 处理数据为空的情况
            if vr_device is None or vr_device == {}:
                # logger.warning("VR 设备数据为空，返回空响应")
                return VRDeviceResponse(vr_device=None)  # 返回 null 而不是空对象
            return VRDeviceResponse(vr_device=vr_device)
        except Exception as e:
            logger.error(f"获取 VR 设备状态失败：{e}")
            raise

    async def get_control_status(self) -> ControlStatus:
        """获取控制状态。

        Returns:
            控制状态响应

        Raises:
            ROS2Exception: 如果 ROS 2 客户端失败
        """

        try:
            # 获取关节传感器数据
            data = await self.ros2_client.get_joint_sensors()

            # 处理数据为空的情况
            if data is None or data == {}:
                logger.warning("控制状态数据为空，返回空响应")
                return ControlStatus(control=[])
            # A2002 设备高度信息
            device_height_info = {
                "allHeight": 1626,  # 总高度
                "upHeight": 602,  # 上部高度
            }

            # 获取关节传感器列表
            joint_sensors = data.get("jointSensors", [])

            # 临时存储需要的关节值
            joint_values = {}  # {joint_name: position}

            # 提取目标关节的值
            for sensor in joint_sensors:
                joint_name = str(sensor.get("joint_name") or sensor.get("jointName", ""))

                if joint_name in self.joint_name_mapping:
                    joint_values[joint_name] = sensor.get("position", 0)

            # 构建控制项列表
            controls = []

            if "joint33" in joint_values and "joint34" in joint_values:
                # 计算整体高度
                height_value = joint_values.get("joint34", 0)
                deg_value = joint_values.get("joint33", 0)

                overall_height = self._calculation_height(
                    height=height_value, deg=deg_value, device_info=device_height_info
                )
                controls.append(ControlItem(name="整体高度", value=overall_height))
            else:
                logger.warning(
                    f"缺少必要的关节数据，无法计算整体高度 (joint33: {'joint33' in joint_values}, joint34: {'joint34' in joint_values})"
                )

            # 添加其他控制项（按映射顺序）
            for joint_name, cn_name in self.joint_name_mapping.items():
                if joint_name in joint_values:
                    controls.append(
                        ControlItem(
                            name=cn_name,
                            value=joint_values[joint_name],
                        )
                    )

            return ControlStatus(control=controls)
        except Exception as e:
            logger.error(f"获取控制状态失败：{e}")
            raise

    def _calculation_height(self, height: float, deg: float, device_info: dict) -> float:
        """计算整体高度。

        公式：allHeight - upHeight + upHeight * cos(deg) - height

        Args:
            height: 升降杠高度
            deg: 腰部俯仰（度数）
            device_info: 设备高度信息 {allHeight, upHeight}

        Returns:
            计算后的整体高度（取整）
        """
        all_height = device_info.get("allHeight", 1626)
        up_height = device_info.get("upHeight", 602)

        rad = deg
        # height 单位是米，转换为毫米
        height_mm = height * 1000

        # 计算高度
        result = all_height - up_height + up_height * math.cos(rad) + height_mm

        return round(result)

    async def set_control_values(self, controls: List[ControlItem]):
        """设置控制值。

        Args:
            controls: 要设置的控制项列表
        Raises:
            ROS2Exception: 如果 ROS 2 客户端失败
        """

        try:
            # 创建反向映射：中文名称 -> joint_name
            cn_to_joint_mapping = {v: k for k, v in self.joint_name_mapping.items()}

            # 转换控制项：将中文名称转换为关节名称
            converted_controls = {}
            for control in controls:
                joint_name = cn_to_joint_mapping.get(control.name, control.name)
                converted_controls[joint_name] = control.value
            await self.ros2_client.set_control_values(converted_controls)
            return {}
        except Exception as e:
            logger.error(f"设置控制值失败：{e}")
            raise

    async def get_combined_status(self) -> CombinedStatusData:
        """获取整合状态（关节传感器 + 电池+VR+ 控制）。

        Returns:
            整合状态数据

        Raises:
            ROS2Exception: 如果 ROS 2 客户端失败
        """
        logger.info("获取整合状态")

        try:
            # 并行获取所有数据
            joint_data, battery_info, vr_device, control_status = await asyncio.gather(
                self.ros2_client.get_joint_sensors(),
                self.ros2_client.get_battery_info(),
                self.ros2_client.get_vr_status(),
                self.get_control_status(),
                return_exceptions=False,
            )

            # 处理关节传感器数据
            joint_sensors = None
            if joint_data and joint_data != {}:
                sensors_list = joint_data.get("jointSensors", [])
                if sensors_list:
                    joint_sensors = [JointSensor(**s) for s in sensors_list]

            # 处理电池数据
            battery = None
            if battery_info and battery_info != {}:
                battery = battery_info if isinstance(battery_info, BatteryInfo) else BatteryInfo(**battery_info)

            # 处理 VR 数据
            vr = None
            if vr_device and vr_device != {}:
                vr = vr_device if isinstance(vr_device, VRDevice) else VRDevice(**vr_device)

            # 处理控制数据（添加升降杠模式）
            controls = []
            if control_status and control_status.control:
                controls = [
                    ControlItemExtended(name=item.name, value=item.value)
                    for item in control_status.control
                ]

            return CombinedStatusData(
                joint_sensors=joint_sensors,
                battery=battery,
                vr_device=vr,
                control=controls if controls else None,
            )

        except Exception as e:
            logger.error(f"获取整合状态失败：{e}")
            raise

    async def get_fault_info(self) -> FaultInfoResponse:
        """获取故障信息。

        Returns:
            故障信息响应

        Raises:
            ROS2Exception: 如果 ROS 2 客户端失败
        """
        # logger.info("获取故障信息")

        try:
            faults = await self.ros2_client.get_fault_info()
            # 处理数据为空的情况
            if faults is None or faults == []:
                # logger.warning("故障信息数据为空，返回空响应")
                return FaultInfoResponse(fault_info=[])  # 返回 null 而不是空数组
            # logger.info(f"获取到 {len(faults)} 条故障记录")
            return FaultInfoResponse(fault_info=faults)
        except Exception as e:
            logger.error(f"获取故障信息失败：{e}")
            raise

    async def get_robot_info(self) -> RobotInfoResponse:
        """获取机器人信息。

        Returns:
            机器人信息响应

        Raises:
            ROS2Exception: 如果 ROS 2 客户端失败
        """
        # logger.info("获取机器人信息")

        try:
            # 从 ROS2 topic 获取 version_list 和 camera_info
            robot_data = await self.ros2_client.get_robot_info()

            # 如果 HTTP 请求失败，使用默认值而不是抛出异常
            http_robot_info = None
            try:
                http_robot_info = await self.robot_info_client.get_robot_info()
            except ExternalServiceException as e:
                logger.warning("HTTP 机器人信息请求失败")
                http_robot_info = RobotInfo(
                    version_list=[],
                    camera_info=CameraInfo(config="", camera_names=[]),
                    machine_type=None,
                    end_effector_type=None,
                    aid=None,
                )

            # 合并数据
            robot_info = RobotInfo(
                version_list=robot_data.version_list if robot_data else None,
                camera_info=robot_data.camera_info if robot_data else None,
                machine_type=http_robot_info.machine_type,
                end_effector_type=http_robot_info.end_effector_type,
                aid=http_robot_info.aid,
            )

            return RobotInfoResponse(robot_info=robot_info)
        except Exception as e:
            logger.error(f"获取机器人信息失败：{e}")
            raise
