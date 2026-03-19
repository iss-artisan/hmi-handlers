"""Agent 客户端实现。"""
import httpx
from loguru import logger
from typing import Optional
from src.core.config import settings
from src.core.exceptions import ExternalServiceException
from src.domain.schemas.registration import HandlerRegistration
from src.application.interfaces.agent_client import IAgentClient


class AgentClient(IAgentClient):
    """Agent 通信的 HTTP 客户端。"""

    def __init__(self):
        """初始化 Agent 客户端。"""
        self.base_url = settings.AGENT_BASE_URL
        self.port = settings.AGENT_PORT
        self.endpoint = settings.AGENT_CAPABILITIES_ENDPOINT
        self._timeout: Optional[httpx.Timeout] = httpx.Timeout(10.0)

    async def register_handler(self, registration: HandlerRegistration) -> bool:
        """向 Agent 注册处理器。

        Args:
            registration: 处理器注册数据

        Returns:
            注册成功返回 True

        Raises:
            ExternalServiceException: 如果注册失败
        """
        url = f"{self.base_url}:{self.port}{self.endpoint}"
        logger.info(f"向 Agent 注册处理器: {url}")

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                logger.info(f"请求参数为：{registration.model_dump(by_alias=True)}")
                response = await client.post(
                    url,
                    json=registration.model_dump(by_alias=True),
                )
                if response.status_code == 200:
                    data = response.json()
                    if data.get("code") == 0:
                        logger.info("处理器注册成功")
                        return True
                    else:
                        error_msg = data.get("message", "未知错误")
                        logger.warning(f"Agent 返回错误: {error_msg}")
                        raise ExternalServiceException(detail=f"Agent 注册失败: {error_msg}")
                else:
                    logger.error(f"Agent 返回状态 {response.status_code}: {response.text}")
                    raise ExternalServiceException(detail=f"Agent 返回状态 {response.status_code}")

        except httpx.TimeoutException as e:
            logger.error(f"Agent 注册超时: {e}")
            raise ExternalServiceException(detail="Agent 请求超时")

        except httpx.HTTPError as e:
            logger.error(f"Agent HTTP 错误: {e}")
            raise ExternalServiceException(detail=f"Agent HTTP 错误: {str(e)}")

        except Exception as e:
            logger.error(f"向 Agent 注册失败: {e}")
            raise ExternalServiceException(detail=f"向 Agent 注册失败: {str(e)}")
