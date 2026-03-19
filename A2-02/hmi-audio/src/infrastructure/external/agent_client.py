"""Agent Client - Agent 客户端服务"""

import asyncio
import sys
from typing import Optional
from loguru import logger

from src.core.config import settings
from src.infrastructure.external.http_client import HttpServiceClient


class AgentClient:
    """Agent 客户端服务 - 负责与 Agent 服务器的交互（能力上报等）"""

    def __init__(self, http_client: HttpServiceClient):
        self.http_client = http_client
        self.agent_ip = settings.AGENT_IP
        self.agent_port = settings.AGENT_PORT
        self.capability_report_url = settings.AGENT_CAPABILITY_REPORT_URL
        self.capability_report_interval = settings.AGENT_CAPABILITY_REPORT_INTERVAL
        self.capability_report_count = settings.AGENT_CAPABILITY_REPORT_COUNT
        self.timeout = settings.AGENT_REQUEST_TIMEOUT
        self._stop_event = asyncio.Event()
        self._task: Optional[asyncio.Task] = None

    def _build_capability_report_url(self) -> str:
        """构建能力上报URL"""
        return f"http://{self.agent_ip}:{self.agent_port}{self.capability_report_url}"

    def _build_capability_report_data(self) -> dict:
        """构建能力上报数据"""
        return {
            "handlerName": settings.APP_NAME,
            "host": "127.0.0.1" if settings.HOST == "0.0.0.0" else settings.HOST,
            "port": settings.PORT,
            "baseUrl": settings.API_PREFIX,
            "modules": settings.MODULES,
        }

    async def _report_capabilities(self) -> bool:
        """上报能力信息，返回是否上报成功"""
        url = self._build_capability_report_url()
        data = self._build_capability_report_data()

        try:
            logger.info(f"上报能力信息 | URL: {url} | Data: {data}")
            response = await self.http_client.post(url, data, timeout=self.timeout)

            if response.get("code") == 0:
                logger.info(f"能力上报成功 | URL: {url}")
                return True

            logger.warning(f"能力上报失败 | URL: {url} | Response: {response}")
            return False

        except Exception as e:
            logger.error(f"能力上报异常 | URL: {url} | Error: {e}", exc_info=True)
            return False

    async def start_capability_report(self):
        """启动能力上报任务

        使用两个配置参数：上报次数 N、上报间隔（秒）。
        - 上报 N 次：即使某一次成功也继续上报，直到完成 N 次（N=-1 表示无限次）。
        - 连续 N 次上报都失败时，关闭当前进程。
        """
        N = self.capability_report_count
        interval = self.capability_report_interval
        if N == -1:
            logger.info(
                f"启动能力上报任务 | 上报次数: 无限 | 间隔: {interval} 秒"
            )
        else:
            logger.info(
                f"启动能力上报任务 | 上报次数: {N} | 间隔: {interval} 秒"
            )

        consecutive_failures = 0
        report_count = 0

        while True:
            success = await self._report_capabilities()
            report_count += 1

            if success:
                consecutive_failures = 0
            else:
                consecutive_failures += 1
                if N != -1 and consecutive_failures >= N:
                    logger.error(
                        f"能力上报连续失败 {N} 次，将关闭当前服务进程"
                    )
                    raise SystemExit(1)

            # 已完成 N 次上报（N != -1 时）
            if N != -1 and report_count >= N:
                logger.info(f"已完成 {N} 次能力上报，任务结束")
                return

            try:
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                logger.info("能力上报任务被取消")
                return

    async def stop(self):
        """停止所有任务"""
        logger.info("正在停止 Agent 客户端...")
        self._stop_event.set()

        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        logger.info("Agent 客户端已停止")
