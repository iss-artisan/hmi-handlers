"""API 依赖注入模块。"""
from loguru import logger

from src.application.services.health_check_service import HealthCheckService
from src.application.services.robot_status_service import RobotStatusService
from src.application.services.registration_service import RegistrationService
from src.infrastructure.external.ros2_client_impl import ROS2Client
from src.infrastructure.external.agent_client_impl import AgentClient
from src.infrastructure.external.robot_info_client_impl import RobotInfoClient
from src.infrastructure.tasks.heartbeat_scheduler import HeartbeatScheduler


# 全局实例（单例模式）
_ros2_client: ROS2Client = None
_agent_client: AgentClient = None
_robot_info_client: RobotInfoClient = None
_heartbeat_scheduler: HeartbeatScheduler = None
_health_check_service: HealthCheckService = None
_robot_status_service: RobotStatusService = None
_registration_service: RegistrationService = None


def get_ros2_client() -> ROS2Client:
    """获取或创建 ROS 2 客户端实例。

    Returns:
        ROS 2 客户端实例
    """
    global _ros2_client
    if _ros2_client is None:
        _ros2_client = ROS2Client()
        logger.info("创建 ROS 2 客户端实例")
    return _ros2_client


def get_agent_client() -> AgentClient:
    """获取或创建 Agent 客户端实例。

    Returns:
        Agent 客户端实例
    """
    global _agent_client
    if _agent_client is None:
        _agent_client = AgentClient()
        logger.info("创建 Agent 客户端实例")
    return _agent_client


def get_robot_info_client() -> RobotInfoClient:
    """获取或创建机器人信息 HTTP 客户端实例。

    Returns:
        机器人信息 HTTP 客户端实例
    """
    global _robot_info_client
    if _robot_info_client is None:
        _robot_info_client = RobotInfoClient()
        logger.info("创建机器人信息 HTTP 客户端实例")
    return _robot_info_client


def get_heartbeat_scheduler() -> HeartbeatScheduler:
    """获取或创建心跳调度器实例。

    Returns:
        心跳调度器实例
    """
    global _heartbeat_scheduler
    if _heartbeat_scheduler is None:
        _heartbeat_scheduler = HeartbeatScheduler(get_registration_service())
        logger.info("创建心跳调度器实例")
    return _heartbeat_scheduler


def get_health_check_service() -> HealthCheckService:
    """获取或创建健康检查服务实例。

    Returns:
        健康检查服务实例
    """
    global _health_check_service
    if _health_check_service is None:
        _health_check_service = HealthCheckService()
        logger.info("创建健康检查服务实例")
    return _health_check_service


def get_robot_status_service() -> RobotStatusService:
    """获取或创建机器人状态服务实例。

    Returns:
        机器人状态服务实例
    """
    global _robot_status_service
    if _robot_status_service is None:
        _robot_status_service = RobotStatusService(
            ros2_client=get_ros2_client(),
            robot_info_client=get_robot_info_client(),
        )
        logger.info("创建机器人状态服务实例")
    return _robot_status_service


def get_registration_service() -> RegistrationService:
    """获取或创建注册服务实例。

    Returns:
        注册服务实例
    """
    global _registration_service
    if _registration_service is None:
        _registration_service = RegistrationService(
            agent_client=get_agent_client(),
            robot_status_service=get_robot_status_service(),
            health_check_service=get_health_check_service(),
        )
        logger.info("创建注册服务实例")
    return _registration_service
