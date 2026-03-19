"""Application use cases - 用例层"""

from src.application.services import BroadcastService


class BroadcastUseCase:
    """处理播报请求用例"""

    def __init__(self, broadcast_service: BroadcastService):
        self.broadcast_service = broadcast_service

    async def health_check(self):
        """健康检查"""
        return await self.broadcast_service.health_check()

    async def audio_play(self, request):
        """执行播报用例"""
        result = await self.broadcast_service.audio_play(request)
        return result

    async def audio_status(self):
        """获取音频状态"""
        result = await self.broadcast_service.audio_status()
        return result

    async def set_audio_status(self, request):
        """调用服务设置音频状态"""
        result = await self.broadcast_service.set_audio_status(request)
        return result
