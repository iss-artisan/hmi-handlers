"""Application layer - 应用服务层"""
from src.infrastructure.external.websocket_client import WebSocketClient
from src.infrastructure.external.http_client import HttpServiceClient
from src.infrastructure.external.agent_client import AgentClient
from src.application.services import BroadcastService
from src.application.use_cases import BroadcastUseCase
from src.core.config import settings

# 初始化 WebSocket 客户端
websocket_client = WebSocketClient()

# 初始化 HTTP 客户端
http_client = HttpServiceClient()

# 初始化 Agent 客户端
agent_client = AgentClient(http_client=http_client)

# 初始化播报服务
broadcast_service = BroadcastService(
    websocket_client=websocket_client,
    voice_announcements=settings.VOICE_ANNOUNCEMENTS,
    default_volume=settings.TTS_DEFAULT_VOLUME,
)

# 初始化用例
broadcast_use_case = BroadcastUseCase(broadcast_service)
