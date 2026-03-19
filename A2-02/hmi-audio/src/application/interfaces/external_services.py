"""External service interfaces - 外部服务接口"""

from abc import ABC, abstractmethod


class IWebSocketClient(ABC):
    """WebSocket客户端接口"""

    @abstractmethod
    async def connect(self, max_attempts: int = 1) -> bool:
        """建立WebSocket连接"""

    @abstractmethod
    async def disconnect(self):
        """断开WebSocket连接"""

    @abstractmethod
    async def send_broadcast(self, broadcast: dict) -> dict:
        """发送播报消息"""

    @abstractmethod
    async def send_and_wait(self, broadcast: dict, timeout: float = 5.0) -> dict:
        """发送消息并等待响应"""

    @abstractmethod
    async def is_connected(self) -> bool:
        """检查连接状态"""


class IHttpServiceClient(ABC):
    """HTTP服务客户端接口"""

    @abstractmethod
    async def post(self, url: str, data: dict, timeout: int = 30) -> dict:
        """发送POST请求"""

    @abstractmethod
    async def get(self, url: str, timeout: int = 30) -> dict:
        """发送GET请求"""
