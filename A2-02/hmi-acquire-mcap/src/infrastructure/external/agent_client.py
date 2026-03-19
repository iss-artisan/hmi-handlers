from __future__ import annotations

import asyncio
import json

from loguru import logger

from src.application.interfaces.external_services import AsyncHttpGateway
from src.core.config import settings
from src.domain.schemas import CapabilityPayload


# agent 能力上报组件，负责定期向 agent 上报当前服务能力。
class AgentCapabilityReporter:
    def __init__(self, http_client: AsyncHttpGateway, payload_factory) -> None:
        self._http_client = http_client
        self._payload_factory = payload_factory
        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()

    async def start(self) -> None:
        # 生命周期内只允许存在一个后台上报任务。
        if self._task is not None and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._report_loop())

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def report_once(self, payload: CapabilityPayload) -> None:
        request_url = settings.agent.capability_report_url
        timeout = settings.agent.request_timeout_seconds
        request_payload = payload.model_dump()
        logger.debug(
            "能力上报请求: method=POST, content_type=application/json, url={}, timeout={}s, payload={}",
            request_url,
            timeout,
            json.dumps(request_payload, ensure_ascii=False),
        )
        await self._http_client.post_json(
            request_url,
            request_payload,
            timeout=timeout,
        )

    async def _report_loop(self) -> None:
        interval = max(settings.agent.report_interval_seconds, 1)
        while not self._stop_event.is_set():
            payload: CapabilityPayload | None = None
            try:
                # 单次上报失败只记录日志，避免影响主服务。
                payload = await self._payload_factory()
                await self.report_once(payload)
            except Exception as exc:  # noqa: BLE001
                payload_text = (
                    json.dumps(payload.model_dump(), ensure_ascii=False)
                    if payload is not None
                    else "<payload_factory_failed>"
                )
                response = getattr(exc, "response", None)
                response_status = getattr(response, "status_code", "<no_response>")
                response_body = getattr(response, "text", "")
                logger.warning(
                    "能力上报失败: error={}, method=POST, url={}, timeout={}s, status={}, response={}, payload={}",
                    exc,
                    settings.agent.capability_report_url,
                    settings.agent.request_timeout_seconds,
                    response_status,
                    response_body,
                    payload_text,
                )

            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=interval)
            except asyncio.TimeoutError:
                continue
