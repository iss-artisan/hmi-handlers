from __future__ import annotations
from loguru import logger
from typing import Any, Dict, Optional

import httpx


class ExternalClients:
    """
    外部 HTTP 客户端封装。

    说明：
    - 下游（mcap/camera）的地址来自它们对 collector 的能力上报（host/port/baseUrl），
      所以这里提供通用 `post_json/put_json`，由调用方拼完整 URL。
    - Agent 的地址来自 `config/config.yaml`（agent.host/port/basePath）。
    """

    def __init__(self, client: httpx.AsyncClient, *, agent_base: str, timeout: float = 5.0):
        self._client = client
        self._agent_base = agent_base.rstrip("/")
        # 显式配置客户端超时时间，确保每次请求都生效
        self._timeout = timeout  # 默认 10.0 秒
        logger.info(f"ExternalClients 初始化：agent_base={self._agent_base}, timeout={self._timeout}s")

    async def post_agent_capabilities(self, payload: Dict[str, Any]) -> None:
        """向 Agent 上报能力：POST {agent_base}/capabilities"""
        logger.info(f"url: {self._agent_base}/capabilities, payload: {payload}")
        await self._client.post(f"{self._agent_base}/capabilities", json=payload)

    async def put_agent_record_status(self, payload: Dict[str, Any]) -> None:
        """通知 Agent 更新采集记录：PUT {agent_base}/record_task/status"""
        logger.info(f"url: {self._agent_base}/record_task/status, payload: {payload}")
        try:
            resp = await self._client.put(f"{self._agent_base}/record_task/status", json=payload)
            data = resp.json()
            logger.info(f"agent请求响应data: {data}")
        except Exception as e:
            logger.error(f"HTTP 请求异常：url={self._agent_base}/record_task/status, err={e}, type={type(e).__name__}")
            raise

    async def post_json(self, url: str, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        通用 POST JSON。

        - **url**：完整 URL（通常由下游 capability 的 host/port/baseUrl 拼接）
        - **payload**：请求体
        - 返回：尽力解析 JSON；失败返回 None
        """
        logger.info(f"通用 POST JSON: post_json url: {url}, payload: {payload}")
        try:
            # 使用客户端配置的超时时间，避免请求无限期挂起
            logger.info(f"开始发送 HTTP POST 请求：url={url}, timeout={self._timeout}s")
            resp = await self._client.post(url, json=payload, timeout=self._timeout)
            logger.info(f"请求已经返回了：post_json url: {url}, status_code={resp.status_code}, payload: {payload}")
            return _safe_json(resp)
        except httpx.TimeoutException as e:
            logger.error(f"HTTP 请求超时：url={url}, timeout={self._timeout}s, err={e}")
            raise
        except httpx.ConnectError as e:
            logger.error(f"HTTP 连接失败：url={url}, err={e}")
            raise
        except httpx.ReadTimeout as e:
            logger.error(f"HTTP 读取超时：url={url}, timeout={self._timeout}s, err={e}")
            raise
        except Exception as e:
            logger.error(f"HTTP 请求异常：url={url}, err={e}, type={type(e).__name__}")
            raise

    async def put_json(self, url: str, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """通用 PUT JSON（同 post_json 约定）。"""
        logger.info(f"通用 PUT JSON: put_json url: {url}, payload: {payload}")
        try:
            logger.info(f"开始发送 HTTP PUT 请求：url={url}, timeout={self._timeout}s")
            resp = await self._client.put(url, json=payload, timeout=self._timeout)
            logger.info(f"请求已经返回了：put_json url: {url}, status_code={resp.status_code}")
            return _safe_json(resp)
        except httpx.TimeoutException as e:
            logger.error(f"HTTP 请求超时：url={url}, timeout={self._timeout}s, err={e}")
            raise
        except httpx.ConnectError as e:
            logger.error(f"HTTP 连接失败：url={url}, err={e}")
            raise
        except httpx.ReadTimeout as e:
            logger.error(f"HTTP 读取超时：url={url}, timeout={self._timeout}s, err={e}")
            raise
        except Exception as e:
            logger.error(f"HTTP 请求异常：url={url}, err={e}, type={type(e).__name__}")
            raise


def join_url(*parts: str) -> str:
    """
    拼接 URL 片段，避免出现多余的斜杠。

    示例：
    - join_url("http://127.0.0.1:5000/api/x", "/y") -> "http://127.0.0.1:5000/api/x/y"
    """
    # 简易拼接：避免出现 //（保留 http://）
    if not parts:
        return ""
    out = parts[0].rstrip("/")
    for p in parts[1:]:
        out += "/" + p.strip("/")
    return out


def _safe_json(resp: httpx.Response) -> Optional[Dict[str, Any]]:
    """安全解析 JSON：非 dict 或解析失败都返回 None。"""
    try:
        j = resp.json()
        if isinstance(j, dict):
            return j
        return None
    except Exception:
        return None

