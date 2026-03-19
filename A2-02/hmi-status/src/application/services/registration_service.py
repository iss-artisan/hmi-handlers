"""注册服务模块。"""
from loguru import logger

from src.core.config import settings
from src.application.interfaces.agent_client import IAgentClient
from src.application.services.robot_status_service import RobotStatusService
from src.application.services.health_check_service import HealthCheckService
from src.domain.schemas.registration import HandlerRegistration


class RegistrationService:
    """处理器与 Agent 注册服务。"""

    def __init__(
        self,
        agent_client: IAgentClient,
        robot_status_service: RobotStatusService,
        health_check_service: HealthCheckService,
    ):
        """初始化注册服务。

        Args:
            agent_client: Agent 客户端实例
            robot_status_service: 机器人状态服务
            health_check_service: 健康检查服务
        """
        self.agent_client = agent_client
        self.robot_status_service = robot_status_service
        self.health_check_service = health_check_service

    async def build_registration(self) -> HandlerRegistration:
        """构建处理器注册数据。

        Returns:
            处理器注册模型
        """
        logger.info("构建处理器注册数据")

        # 获取机器人信息
        robot_info_response = await self.robot_status_service.get_robot_info()
        robot_info = robot_info_response.robot_info

        # 构建模块配置
        modules = settings.MODULES.get("modules")
        return HandlerRegistration(
            handler_name=settings.handler_name,
            host="127.0.0.1" if settings.HOST == "0.0.0.0" else settings.HOST,
            port=settings.PORT,
            base_url=settings.API_V2_PREFIX,
            robot_info=robot_info,
            modules=modules,
        )

    async def register_with_agent(self) -> bool:
        """向 Agent 注册处理器。

        Returns:
            注册成功返回 True
        """
        # logger.info("向 Agent 注册处理器")

        try:
            registration = await self.build_registration()
            success = await self.agent_client.register_handler(registration)

            if success:
                logger.info("处理器成功注册到 Agent")
            else:
                logger.warning("处理器注册失败")

            return success
        except Exception as e:
            logger.error(f"向 Agent 注册失败: {e}")
            raise
