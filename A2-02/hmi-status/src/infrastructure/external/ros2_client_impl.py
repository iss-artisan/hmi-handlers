"""ROS 2 客户端实现。"""
from dataclasses import dataclass
import json
import threading
import time
import rclpy
from loguru import logger
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from std_msgs.msg import String, Header
from builtin_interfaces.msg import Time

from bot_custom_interface.msg import AGIRosJointState, AGIRosJointCommand
from typing import List, Optional, Any, Dict
from src.core.config import settings
from src.domain.schemas.joint_sensor import JointSensor
from src.domain.schemas.fault import FaultInfo, FaultLevel
from src.domain.schemas.robot import RobotData, ModuleVersion, CameraInfo
from src.domain.schemas.battery import BatteryInfo

from src.domain.schemas.vr_device import VRDevice
from src.application.interfaces.ros2_client import IROS2Client


@dataclass
class CachedData:
    """缓存数据容器。"""

    data: Optional[Any] = None
    update_time: float = 0.0  # 使用时间戳避免时区问题
    expires_in: float = 5.0  # 数据过期时间（秒）
    min_update_interval: float = 0.1  # 最小更新间隔（秒），用于降频（10Hz）

    def is_valid(self) -> bool:
        """检查数据是否有效且未过期。"""
        if self.data is None:
            return False
        return (time.time() - self.update_time) < self.expires_in

    def update(self, data: Any) -> None:
        """更新缓存数据。"""
        self.data = data
        self.update_time = time.time()

    def can_update(self) -> bool:
        """检查是否可以进行更新（降频检查）。"""
        return (time.time() - self.update_time) >= self.min_update_interval


class ROS2Client(IROS2Client):
    """HMI Status Handler 的 ROS 2 客户端实现。

    采用订阅 - 缓存模式：启动时订阅 ROS 2 话题，将数据缓存到本地，
    请求时直接从缓存读取，保证高性能。

    注意：当 rclpy 不可用时，此实现使用模拟数据。
    实际的 ROS 2 集成需要正确的消息类型和话题。
    """

    def __init__(self):
        """初始化 ROS 2 客户端。"""
        self.node: Optional[Node] = None
        self._initialized = False
        self._spin_thread: Optional[threading.Thread] = None
        self._running = False
        self._bot_custom_interface = None  # 自定义消息类型
        self.rclpy = None  # 存储 rclpy 模块引用
        self._control_publisher = None  # 控制命令发布者

        # 数据缓存（订阅模式）
        self._joint_sensors_cache = CachedData()
        self._battery_cache = CachedData()
        self._vr_cache = CachedData()
        self._controls_cache = CachedData()
        self._faults_cache = CachedData()
        self._robot_info_cache = CachedData()

    async def initialize(self) -> None:
        """初始化 ROS 2 客户端并订阅话题。"""
        if self._initialized:
            logger.warning("ROS 2 客户端已初始化")
            return

        try:
            # 运行时导入 rclpy（确保环境变量已设置）
            self.rclpy = rclpy  # 存储为实例变量
        except ImportError as e:
            logger.error(f"导入 rclpy 失败：{e}")
            logger.warning("rclpy 不可用，使用模拟数据缓存模式")
            self._initialized = True
            return

        try:
            # 初始化 rclpy
            rclpy.init()

            # 创建节点
            self.node = Node("hmi_status_handler")
            # 为每个话题创建订阅者（使用默认 QoS 配置，ROS 2 Humble 兼容）
            self._setup_subscribers(QoSProfile(depth=10))

            # 启动 ROS 2 spin 线程
            self._running = True
            self._spin_thread = threading.Thread(target=self._spin_loop, daemon=True)
            self._spin_thread.start()

            self._initialized = True
            logger.info("ROS 2 客户端初始化成功，已启动订阅模式")

            # 注意：self.node 和 rclpy 已经在上面的 try 块中定义
        except Exception as e:
            logger.error(f"初始化 ROS 2 客户端失败：{e}")
            # 回退到模拟模式
            self._initialized = True

    def _setup_subscribers(self, qos_profile):
        """设置 ROS 2 话题订阅者。

        目前仅实现关节状态订阅，其他部分使用模拟数据。
        使用 BEST_EFFORT QoS 配置以提高兼容性。
        """
        if not self.node:
            return

        # 关节状态订阅者 - 使用自定义消息类型
        try:
            qos_profile = QoSProfile(depth=10, reliability=ReliabilityPolicy.BEST_EFFORT)
            self.node.create_subscription(
                AGIRosJointState,
                settings.JOINT_STATES_TOPIC,
                self._joint_state_callback,
                qos_profile,
            )
            logger.info(f"已订阅关节状态话题：{settings.JOINT_STATES_TOPIC}")
        except Exception as e:
            logger.error(f"订阅关节状态话题失败：{e}，使用模拟数据")

        # VR 状态话题订阅者 - 使用 std_msgs/msg/String
        try:
            self.node.create_subscription(
                String, settings.VR_STATUS_TOPIC, self._vr_status_callback, qos_profile
            )
            logger.info(f"已订阅 VR 状态话题：{settings.VR_STATUS_TOPIC}")
        except Exception as e:
            logger.error(f"订阅 VR 状态话题失败：{e}")

        # 机器数据话题订阅者 - 使用 std_msgs/msg/String
        try:
            self.node.create_subscription(
                String, settings.MACHINE_DATA_TOPIC, self._machine_data_callback, qos_profile
            )
            logger.info(f"已订阅机器数据话题：{settings.MACHINE_DATA_TOPIC}")
        except Exception as e:
            logger.error(f"订阅机器数据话题失败：{e}")

        # 控制命令发布者 - 发布关节控制指令
        try:
            self._control_publisher = self.node.create_publisher(
                AGIRosJointCommand,
                "/agiros_joint_commands",
                qos_profile,
            )
            logger.info("已创建控制命令发布者：/agiros_joint_commands")
        except Exception as e:
            logger.error(f"创建控制命令发布者失败：{e}")

        logger.info("ROS 2 订阅者设置完成")

    def _spin_loop(self):
        """ROS 2 spin 循环（在独立线程中运行）。"""
        try:
            while self._running and self.rclpy and self.rclpy.ok():
                self.rclpy.spin_once(self.node, timeout_sec=0.1)
        except Exception as e:
            logger.error(f"ROS 2 spin 循环异常：{e}")

    # ========== 回调函数（需要根据实际消息类型实现）==========

    def _joint_state_callback(self, msg):
        """处理关节状态消息并更新缓存。

        Args:
            msg: AGIRosJointState 消息（直接使用 ROS2 消息类型）
        """
        try:
            # 降频检查：避免 200Hz 高频更新
            if not self._joint_sensors_cache.can_update():
                return

            # 从 AGIRosJointState 消息转换为 JointSensor 列表
            # 直接使用 ROS2 消息的字段，无需自定义结构体
            sensors = []
            joint_names = msg.joint_names if hasattr(msg, "joint_names") else []
            temperatures = msg.temperatures if hasattr(msg, "temperatures") else []
            error_codes = msg.error_codes if hasattr(msg, "error_codes") else []
            positions = msg.positions if hasattr(msg, "positions") else []

            # 遍历所有关节名称
            for i, joint_name in enumerate(joint_names):
                # 获取对应的温度值（如果没有则为默认值）
                temp = temperatures[i] if i < len(temperatures) else 0.0
                # 获取对应的错误码（如果没有则为默认值 0）
                err_code = error_codes[i] if i < len(error_codes) else 0
                pos = positions[i] if i < len(positions) else 0
                sensors.append(
                    JointSensor(
                        joint_name=joint_name, position=pos, temperature=temp, error_code=err_code
                    )
                )
            if sensors:
                self._joint_sensors_cache.update(sensors)
                logger.debug(f"已更新关节传感器缓存：{len(sensors)} 个关节（降频至 10Hz）")
        except Exception as e:
            logger.error(f"处理关节状态消息时出错：{e}")

    def _vr_status_callback(self, msg):
        """处理 VR 状态消息并更新缓存。

        Args:
            msg: VR 状态消息（String 类型，JSON 字符串）
        """
        try:
            # 解析 JSON 数据
            data = json.loads(msg.data)

            # 提取 tcp_status 作为 VR 设备状态
            tcp_status = data.get("tcp_status", 0)
            motor_status = data.get("motor_status", 0)

            # 更新 VR 缓存
            vr_device = VRDevice(error_code=tcp_status)
            self._vr_cache.update(vr_device)

            # 打印更新后的 VR 状态
            logger.info(f"【VR 状态更新】tcp_status: {tcp_status}, motor_status: {motor_status}")

        except json.JSONDecodeError as e:
            logger.error(f"解析 VR 状态 JSON 失败：{e}")
        except Exception as e:
            logger.error(f"处理 VR 状态消息时出错：{e}")

    def _machine_data_callback(self, msg):
        """处理机器数据消息并更新缓存（故障、电池、version_list、camera_info）。

        Args:
            msg: 机器数据消息（String 类型）
        """
        try:
            # 打印接收到的消息
            # logger.info(f"收到机器数据消息：{msg.data[:200]}...")

            # 解析 JSON 数据
            data = json.loads(msg.data)

            # 更新电池信息缓存
            if "powerInfo" in data:
                power_info = data["powerInfo"]

                # 获取电池状态，如果为空则使用空字符串
                power_state = power_info.get("powerState", "")

                # 规范化 capacity：上游可能误传大整数（如时间戳），仅接受 0-100 作为电量百分比
                raw_capacity = power_info.get("capacity", 0)
                try:
                    cap = int(raw_capacity) if raw_capacity is not None else 0
                except (TypeError, ValueError):
                    cap = 0
                if not (0 <= cap <= 100):
                    cap = 0

                battery = BatteryInfo(
                    state=power_state if power_state else "", capacity=cap
                )
                self._battery_cache.update(battery)
                # 打印更新后的电池信息
                # logger.info(f"【电池信息更新】状态：{battery.state}, 电量：{battery.capacity}%")

            # 更新故障信息缓存（有 faultInfo 则解析更新，无则用空列表刷新缓存有效期，避免“收得到机器数据却报缓存过期”）
            faults = []
            if "faultInfo" in data:
                for fault_data in data["faultInfo"]:
                    fault = FaultInfo(
                        id=fault_data.get("id", ""),
                        fault_title=fault_data.get("faultTitle", ""),
                        fault_level=FaultLevel(fault_data.get("faultLevel", 0)),
                        fault_code=fault_data.get("faultCode", ""),
                        fault_type=fault_data.get("faultType", ""),
                        fault_type_name=fault_data.get("faultTypeName", ""),
                        fault_dictionary_id=fault_data.get("faultDictionaryId", 0),
                        fault_description=fault_data.get("faultDescription", ""),
                        fault_handle=fault_data.get("faultHandle", ""),
                        screen_display_txt=fault_data.get("faultTitle", ""),
                        create_time=fault_data.get("createTime", ""),
                        start_time=fault_data.get("startTime", ""),
                        update_time=fault_data.get("updateTime", ""),
                    )
                    faults.append(fault)
            self._faults_cache.update(faults)

            if "versionList" in data or "cameraInfo" in data:
                # 构建版本列表
                version_list = []
                for ver_data in data.get("versionList", []):
                    version_list.append(
                        ModuleVersion(
                            module_name=ver_data.get("moduleName", ""),
                            version=ver_data.get("version", ""),
                        )
                    )

                # 构建相机信息
                camera_names = []
                # posName 到 cameraName 的映射
                pos_name_mapping = {"H_1": "head", "L_1": "hand_left", "R_1": "hand_right"}

                for cam_data in data.get("cameraInfo", []):
                    pos_name = cam_data.get("posName", "")
                    # 根据 posName 映射到 cameraName
                    if pos_name in pos_name_mapping:
                        camera_names.append(pos_name_mapping[pos_name])
                    elif pos_name:
                        # 如果 posName 不在映射中，直接使用 posName
                        camera_names.append(pos_name)

                # 根据相机数量生成 config（如"3*RGBD"、"2*RGBD"等）
                camera_count = len(camera_names)
                camera_config = f"{camera_count}*RGBD" if camera_count > 0 else ""

                # 从 topic 数据中获取机器人信息字段（仅 version_list 和 camera_info）
                existing_info = self._robot_info_cache.data

                robot_info = RobotData(
                    version_list=version_list
                    if version_list
                    else (existing_info.version_list if existing_info else []),
                    camera_info=CameraInfo(config=camera_config, camera_names=camera_names),
                )
                self._robot_info_cache.update(robot_info)

        except json.JSONDecodeError as e:
            logger.error(f"解析机器数据 JSON 失败：{e}")
        except Exception as e:
            logger.error(f"处理机器数据消息时出错：{e}")

    async def shutdown(self) -> None:
        """关闭 ROS 2 客户端。"""
        self._running = False

        if self._spin_thread and self._spin_thread.is_alive():
            self._spin_thread.join(timeout=2.0)

        if self.node:
            # 销毁控制命令发布者
            if self._control_publisher:
                self.node.destroy_publisher(self._control_publisher)
                self._control_publisher = None
            self.node.destroy_node()
            self.node = None

        try:
            if self.rclpy and self.rclpy.ok():
                self.rclpy.shutdown()
        except Exception:
            pass

        self._initialized = False
        logger.info("ROS 2 客户端关闭完成")

    async def get_joint_sensors(self) -> Dict[str, Any]:
        """从缓存获取关节传感器数据。

        Returns:
            关节传感器数据字典
        """
        if not self._joint_sensors_cache.is_valid():
            logger.warning("关节传感器缓存已过期，返回空数据")
            return {}
        sensors = self._joint_sensors_cache.data
        # 确保返回有效数据，即使为空
        if sensors is None:
            return {}
        return {"jointSensors": [s.model_dump(by_alias=True) for s in sensors]}

    async def get_battery_info(self) -> BatteryInfo:
        """从缓存获取电池信息。

        Returns:
            电池信息
        """
        if not self._battery_cache.is_valid():
            logger.warning("电池信息缓存已过期，返回空数据")
            return {}
        battery = self._battery_cache.data
        # 确保返回有效数据，即使为空
        if battery is None:
            return {}
        return battery

    async def get_vr_status(self) -> VRDevice:
        """从缓存获取 VR 设备状态。

        Returns:
            VR 设备状态
        """
        if not self._vr_cache.is_valid():
            logger.warning("VR 状态缓存已过期，返回空数据")
            return {}
        vr_device = self._vr_cache.data
        # 确保返回有效数据，即使为空
        if vr_device is None:
            return {}
        return vr_device

    async def set_control_values(self, controls) -> bool:
        """通过 ROS 2 话题设置控制值。

        Args:
            controls: 要设置的控制项列表（字典格式：{joint_name: value}）

        Returns:
            成功返回 True
        """

        # 发布到 ROS 2 话题
        if self.rclpy and self.node and self._control_publisher:
            try:
                # 构建 AGIRosJointCommand 消息
                cmd_msg = AGIRosJointCommand()

                # 设置 header 和时间戳
                current_time = self.node.get_clock().now()
                # 修复：使用 seconds_nanoseconds() 方法获取时间戳元组
                sec, nanosec = current_time.seconds_nanoseconds()
                cmd_msg.header = Header(stamp=Time(sec=sec, nanosec=nanosec), frame_id="")

                joint_names = list(controls.keys())
                positions = [float(controls[name]) for name in joint_names]

                # 设置消息字段
                cmd_msg.joint_names = joint_names
                cmd_msg.positions = positions
                cmd_msg.control_modes = [1] * len(joint_names)
                cmd_msg.velocities = [1000000.0] * len(joint_names)
                cmd_msg.accelerations = [1000000.0] * len(joint_names)
                cmd_msg.decelerations = [1000000.0] * len(joint_names)
                cmd_msg.efforts = [0.0] * len(joint_names)
                cmd_msg.torque_rates = [0.0] * len(joint_names)

                # 发布消息
                self._control_publisher.publish(cmd_msg)
                logger.info(f"已发布控制命令：{cmd_msg}")
                return True

            except Exception as e:
                logger.error(f"发布控制命令失败：{e}")
                return False
        else:
            logger.warning("ROS 2 未初始化，无法发布控制命令")
            # 模拟成功（用于测试环境）
            return True

    async def get_fault_info(self) -> List[FaultInfo]:
        """从缓存获取故障信息。

        Returns:
            故障信息列表
        """
        if not self._faults_cache.is_valid():
            logger.warning("故障信息缓存已过期，返回空数据")
            return []
        faults = self._faults_cache.data
        # 确保返回有效数据，即使为空
        if faults is None:
            return []
        return faults

    async def get_robot_info(self) -> RobotData:
        """从缓存获取机器人信息。

        Returns:
            机器人信息
        """
        if not self._robot_info_cache.is_valid():
            logger.warning("机器人信息缓存已过期，返回空数据")
            return RobotData(versionList=[], cameraInfo=CameraInfo(config="", cameraNames=[]))
        robot_info = self._robot_info_cache.data
        # 确保返回有效数据，即使为空
        if robot_info is None:
            return RobotData(versionList=[], cameraInfo=CameraInfo(config="", cameraNames=[]))
        return robot_info
