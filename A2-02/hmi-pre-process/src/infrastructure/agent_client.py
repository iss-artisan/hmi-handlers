from __future__ import annotations

from typing import Any, Dict, Optional

import httpx
from loguru import logger

from core.config import settings
from core.error_codes import Errors
from core.exceptions import AppError


class AgentClient:
    def __init__(
        self,
        base_url: str,
        timeout_seconds: float,
        *,
        client: Optional[httpx.AsyncClient] = None,
    ):
        self._base_url = base_url
        self._timeout = timeout_seconds
        self._client = client or httpx.AsyncClient(
            base_url=self._base_url,
            timeout=httpx.Timeout(self._timeout),
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def report_capabilities(self) -> None:
        payload = {
            "handlerName": settings.HANDLER_NAME,
            "host": "127.0.0.1" if settings.HOST == "0.0.0.0" else settings.HOST,
            "port": settings.PORT,
            "baseUrl": settings.API_PREFIX,
            "modules": settings.MODULES,
        }
        path = settings.AGENT_CAPABILITIES_PATH
        full_url = f"{self._base_url.rstrip('/')}{path}"
        try:
            logger.info(f"上报能力 URL: {full_url}, payload: {payload}")
            resp = await self._client.post(full_url, json=payload)
            resp.raise_for_status()
        except Exception as e:
            logger.warning(f"能力上报失败: {e}")
            raise AppError(Errors.AGENT_REQUEST_FAILED, str(e))

    async def update_record_status(
        self,
        *,
        episode_id: int,
        collect_status: int,
        preprocess_info: Optional[Dict[str, Any]] = None,
        error_code: Optional[int] = None,
        error_msg: Optional[str] = None,
    ) -> None:
        payload: Dict[str, Any] = {
            "episodeId": episode_id,
            "statusInfo": {"collectStatus": collect_status},
        }
        if preprocess_info is not None:
            payload["preprocessInfo"] = preprocess_info
        if error_code is not None:
            payload["errorCode"] = error_code
        if error_msg is not None:
            payload["errorMsg"] = error_msg

        path = settings.AGENT_RECORD_STATUS_PATH
        full_url = f"{self._base_url.rstrip('/')}{path}"
        try:
            logger.info(f"回写采集记录 URL: {full_url}, payload: {payload}")
            resp = await self._client.put(full_url, json=payload)
            resp.raise_for_status()
        except Exception as e:
            # 说明：回写失败不再中断预处理主流程，只记录告警日志。
            logger.warning(f"回写采集记录失败: {e}; url={full_url}, payload={payload}")
