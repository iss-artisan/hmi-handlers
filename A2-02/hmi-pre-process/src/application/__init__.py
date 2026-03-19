"""应用层：统一装配 Service / UseCase 单例。"""

from core.config import settings
from infrastructure.agent_client import AgentClient
from application.services.preprocess_service import PreprocessService
from application.services.preprocess_task_manager import PreprocessTaskManager

# 基础服务
agent_client = AgentClient(
    base_url=settings.AGENT_BASE_URL,
    timeout_seconds=settings.AGENT_TIMEOUT_SECONDS,
)

# 领域服务
preprocess_task_manager = PreprocessTaskManager()
preprocess_service = PreprocessService(agent_client)
