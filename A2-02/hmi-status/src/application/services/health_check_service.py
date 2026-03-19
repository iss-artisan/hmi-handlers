"""健康检查服务模块。"""
from loguru import logger
from typing import List

from src.core.config import settings
from src.domain.schemas.health import HealthCheckResponse


class HealthCheckService:
    """健康检查服务。"""

    def __init__(self):
        """初始化健康检查服务。"""
        pass

    async def check_health(self) -> HealthCheckResponse:
        """执行健康检查。

        Returns:
            健康检查响应
        """
        logger.info("执行健康检查")

        return HealthCheckResponse(
            handler_name=settings.handler_name,
            host="127.0.0.1" if settings.HOST == "0.0.0.0" else settings.HOST,
            port=settings.PORT,
            base_url=settings.API_V2_PREFIX,
            modules=settings.MODULES.get("modules"),
        )

    def get_supported_modules(self) -> List[str]:
        """获取支持的模块列表。

        Returns:
            模块名称列表
        """
        return self._modules
