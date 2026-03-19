"""Application services - 业务服务"""
import time
from typing import Optional
from loguru import logger
from src.core.config import settings
from src.domain.schemas import AudioPlayRequest, AudioStatusRequest
from src.domain.enums import ReportType
from src.application.interfaces.external_services import IWebSocketClient
from src.core.exceptions import VoiceException
from src.core.error_codes import VoiceErrors


class BroadcastService:
    """语音播报服务"""

    def __init__(
        self,
        websocket_client: IWebSocketClient,
        voice_announcements: dict,
        default_volume: int = 100,
    ):
        self.websocket_client = websocket_client
        self.voice_announcements = voice_announcements
        self.default_volume = default_volume

    async def health_check(self):
        """健康检测"""
        return {
            "handlerName": settings.APP_NAME,
            "port": settings.PORT,
            "base_url": settings.API_PREFIX,
            "modules": settings.MODULES,
        }

    async def audio_play(self, request: AudioPlayRequest):
        """执行语音播报"""
        # 构建播报消息
        broadcast_msg = self._build_broadcast(request)
        logger.info(f"准备发送播报消息: {broadcast_msg}")
        # 发送播报消息（失败由 WebSocketClient 统一抛异常）
        await self.websocket_client.send_broadcast(broadcast_msg)
        return {}

    async def audio_status(self) -> dict:
        """查询音频状态"""
        # 构建查询音频状态消息
        request_id = int(time.time() * 1000)
        status_msg = {
            "request_id": request_id,  # 标识唯一请求记录（int类型）
            "event_type": "request.voice_value",  # 固定值
        }
        response = await self.websocket_client.send_and_wait(status_msg, timeout=5.0)
        logger.info(f"查询音频状态成功 | request_id: {request_id} | 响应: {response}")
        return {"microphone": {"status": int(response.get("switch_value"))}}

    async def set_audio_status(self, request: AudioStatusRequest):
        """音频设置"""
        request_id = int(time.time() * 1000)
        status_msg = {
            "request_id": request_id,
            "event_type": "request.voice_switch",
            "switch_value": str(request.microphone.status),
        }
        logger.info(f"设置音频状态消息: {status_msg}")
        await self.websocket_client.send_broadcast(status_msg)
        return {}

    def _build_broadcast(self, request: AudioPlayRequest):
        """构建播报消息"""
        request_id = request.id
        report_type = request.reportType
        status_flag = request.statusFlag
        numeric_data = request.numericData
        text, audio_path = self._get_broadcast_content(report_type, status_flag, numeric_data)
        return {
            "request_id": request_id,  # 标识唯一请求记录（int类型）
            "event_type": "request.tts_play",  # 固定值
            "text": text,  # 播报文本，不能跟audio_path同时为空
            "volume": self.default_volume,  # 音量，0-100，默认100
            "tts_type": None,  #
            "audio_path": audio_path,
        }

    def _get_broadcast_content(
        self, report_type: int, status_flag: int, numeric_data: int
    ) -> tuple[Optional[str], Optional[str]]:
        """根据请求类型获取播报内容"""
        text = None
        audio_path = None
        if report_type == ReportType.STATUS_CHECK_AND_WARNING:
            # 状态检查与预警
            if status_flag == 1:
                text = "本体运行正常"
            else:
                text = "电机状态异常"
            audio_path = self.voice_announcements.get(text) if text else None
        elif report_type == ReportType.TASK_COUNTDOWN_REPORT:
            # 任务倒计时播报
            numeric_data = str(numeric_data) if numeric_data else ""
            text = numeric_data
            audio_path = self.voice_announcements.get(numeric_data) if numeric_data else None
        elif report_type == ReportType.TASK_END_REPORT:
            # 任务结束播报
            if status_flag == 1:
                text = "采集任务结束,预校验通过"
            else:
                text = "采集任务结束,预校验失败"
            audio_path = self.voice_announcements.get(text) if text else None
        elif report_type == ReportType.BATTERY_LEVEL_REPORT:
            # 电池电量播报
            text = "电量不足,请及时充电"
            audio_path = self.voice_announcements.get(text) if text else None
        else:
            # 未知类型
            text = f"收到未知类型消息，类型代码：{report_type}"

        return text, audio_path
