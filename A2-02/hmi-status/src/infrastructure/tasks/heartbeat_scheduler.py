"""心跳调度器模块。"""
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from typing import Optional
from loguru import logger
import os

from src.core.config import settings
from src.application.services.registration_service import RegistrationService


class HeartbeatScheduler:
    """向 Agent 发送主动上报（心跳）的调度器。"""

    def __init__(self, registration_service: RegistrationService):
        """初始化心跳调度器。

        Args:
            registration_service: 注册服务实例
        """
        self.registration_service = registration_service
        self.scheduler: Optional[AsyncIOScheduler] = None
        self._running = False
        # 已经上报的次数
        self._attempts = 0
        # 是否曾经有过成功上报
        self._any_success = False
        # 最大上报次数从配置中读取，便于按环境调整
        # -1 表示无限次上报
        self._max_retries = settings.HEARTBEAT_MAX_RETRIES

    async def start(self) -> None:
        """启动心跳调度器，并在程序启动时立即主动上报一次。"""
        if self._running:
            logger.warning("心跳调度器已在运行")
            return

        logger.info("启动心跳调度器")

        try:
            # 配置定时任务，间隔时间从配置中读取
            self.scheduler = AsyncIOScheduler()
            self.scheduler.add_job(
                self._send_heartbeat_task,
                "interval",
                seconds=settings.HEARTBEAT_RETRY_INTERVAL,
                id="heartbeat",
                replace_existing=True,
            )
            self.scheduler.start()
            self._running = True
            self._attempts = 0
            logger.info(
                f"心跳调度器已启动（重试间隔: {settings.HEARTBEAT_RETRY_INTERVAL}秒，最大重试次数: {self._max_retries}）"
            )

            # 程序启动时立即进行第一次主动上报
            await self._send_heartbeat_task()

        except Exception as e:
            logger.error(f"启动心跳调度器失败: {e}")
            raise

    async def stop(self) -> None:
        """停止心跳调度器。"""
        if not self._running:
            return

        logger.info("停止心跳调度器")

        if self.scheduler:
            self.scheduler.shutdown()
            self.scheduler = None

        self._running = False
        logger.info("心跳调度器已停止")

    async def _send_heartbeat_task(self) -> None:
        """发送心跳任务：向 Agent 主动上报并根据结果决定是否继续重试或退出程序。"""
        self._attempts += 1
        logger.info(f"第 {self._attempts} 次向 Agent 主动上报")

        try:
            success = await self.registration_service.register_with_agent()

            if success:
                # 记录至少有一次上报成功
                self._any_success = True
                logger.info("Agent 响应正常，本次主动上报成功")
            else:
                logger.warning("Agent 注册返回失败，本次主动上报失败")

        except Exception as e:
            logger.error(f"心跳任务错误（主动上报失败）: {e}")

        # 处理上报次数与退出逻辑（次数与间隔由配置控制）
        # -1 表示无限次上报，不做次数限制
        if self._max_retries != -1 and self._attempts >= self._max_retries:
            if not self._any_success:
                # 达到最大上报次数且全部都是失败，需要退出关闭自身进程
                logger.error(
                    f"已达到最大上报次数 {self._max_retries} 且全部上报失败，准备关闭当前程序"
                )
                await self.stop()
                os._exit(1)
            else:
                # 达到最大上报次数但期间存在成功上报，仅停止后续上报
                logger.info(
                    f"已达到最大上报次数 {self._max_retries}，且存在成功上报，停止后续主动上报"
                )
                await self.stop()
        else:
            # 未达到最大上报次数（或配置为无限次），等待调度器按间隔继续执行
            logger.info(
                f"本次主动上报结束，将在 {settings.HEARTBEAT_RETRY_INTERVAL} 秒后进行下一次上报"
            )
